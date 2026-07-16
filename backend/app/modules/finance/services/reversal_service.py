from datetime import UTC, datetime
from decimal import Decimal
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.audit_service import AuditService
from app.models.real_estate import Payment, Receipt
from app.modules.finance.constants import OPEN_RECEIVABLE_STATUSES
from app.modules.finance.services.calculator import FinanceCalculator
from app.modules.finance.services.receivable_service import ReceivableService
from app.modules.sales.schemas.finance_inputs import PaymentReversalRequest
from app.modules.sales.services.finance_helper import SaleFinanceHelper
from app.modules.workflow.domain.exceptions import WorkflowRuleViolationError
from app.models.finance_receivables import Receivable


class ReversalService:
    @staticmethod
    async def reverse_payment(
        db: AsyncSession,
        payment_id: UUID,
        data: PaymentReversalRequest,
        *,
        user_id: UUID | None,
    ) -> Payment:
        from app.platform.invariants.compat import run_or_workflow
        from app.platform.invariants.context import InvariantContext
        from app.platform.invariants.engine import InvariantEngine
        from app.platform.invariants.operations import InvariantOperation

        reverse_amount = (
            Decimal(str(data.partial_amount)) if data.partial_amount else None
        )
        await run_or_workflow(
            InvariantEngine.assert_operation(
                db,
                InvariantOperation.PAYMENT_REVERSE,
                InvariantContext(
                    payment_id=payment_id,
                    amount=reverse_amount,
                    user_id=user_id,
                ),
            )
        )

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

        now = datetime.now(UTC)
        open_receivables = (
            await db.execute(
                select(Receivable).where(
                    Receivable.payment_id == payment.id,
                    Receivable.deleted_at.is_(None),
                    Receivable.status.in_(tuple(OPEN_RECEIVABLE_STATUSES)),
                )
            )
        ).scalars().all()
        for receivable in open_receivables:
            receivable.status = 'settled'
            receivable.settled_at = now
            receivable.principal_balance = Decimal('0')
            receivable.interest_balance = Decimal('0')
            receivable.penalty_balance = Decimal('0')

        await db.flush()
        if reverse_amount > 0:
            await ReceivableService.log_event(
                db,
                contract_id=payment.contract_id,
                event_type='payment_reversal',
                user_id=user_id,
                payment_id=payment.id,
                amount=reverse_amount,
                metadata={'reason': data.reason, 'new_status': payment.status},
            )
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
