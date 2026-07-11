from datetime import UTC, datetime
from decimal import Decimal
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.audit_service import AuditService
from app.models.real_estate import Payment, Receipt
from app.modules.finance.services.calculator import FinanceCalculator
from app.modules.sales.schemas.finance_inputs import PaymentReversalRequest
from app.modules.sales.services.finance_helper import SaleFinanceHelper
from app.modules.workflow.domain.exceptions import WorkflowRuleViolationError


class ReversalService:
    @staticmethod
    async def reverse_payment(
        db: AsyncSession,
        payment_id: UUID,
        data: PaymentReversalRequest,
        *,
        user_id: UUID | None,
    ) -> Payment:
        payment = (
            await db.execute(
                select(Payment)
                .options(selectinload(Payment.receipts))
                .where(Payment.id == payment_id, Payment.deleted_at.is_(None))
                .with_for_update()
            )
        ).scalar_one_or_none()
        if not payment:
            raise WorkflowRuleViolationError('Prestação não encontrada')
        if payment.status not in {'paid', 'partial'}:
            raise WorkflowRuleViolationError('Só pagamentos efectuados podem ser estornados')

        contract = await SaleFinanceHelper.get_contract_with_payments(db, payment.contract_id)
        if not contract or contract.status == 'paid_off':
            raise WorkflowRuleViolationError(
                'Não é possível estornar pagamentos de contrato quitado'
            )

        amount_paid = Decimal(str(payment.amount_paid))
        reverse_amount = Decimal(str(data.partial_amount)) if data.partial_amount else amount_paid
        if reverse_amount > amount_paid:
            raise WorkflowRuleViolationError('Valor de estorno excede o valor pago')

        new_paid = amount_paid - reverse_amount
        payment.amount_paid = new_paid
        if new_paid <= 0:
            payment.status = 'refunded'
            payment.paid_at = None
        elif new_paid < (
            Decimal(str(payment.amount_due))
            + FinanceCalculator.penalty_for_payment(payment)
            - FinanceCalculator.discount_for_payment(payment)
        ):
            payment.status = 'partial'
        else:
            payment.status = 'paid'

        for receipt in payment.receipts:
            if receipt.deleted_at is None and receipt.status == 'issued':
                receipt.status = 'cancelled'
                receipt.notes = data.reason
                await AuditService.log(
                    db,
                    user_id=user_id,
                    action='receipt.cancel',
                    entity_name='receipt',
                    entity_id=receipt.id,
                    new_values={'reason': data.reason},
                )

        await db.flush()
        await AuditService.log(
            db,
            user_id=user_id,
            action='payment.reverse',
            entity_name='payment',
            entity_id=payment.id,
            new_values={
                'reverse_amount': str(reverse_amount),
                'reason': data.reason,
                'new_status': payment.status,
                'remaining_paid': str(new_paid),
            },
        )
        await db.refresh(payment)
        return payment
