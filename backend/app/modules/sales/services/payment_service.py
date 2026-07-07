from datetime import UTC, datetime
from decimal import Decimal
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.audit_service import AuditService
from app.models.real_estate import Payment, Receipt
from app.modules.sales.schemas.sale import PaymentRegister
from app.modules.sales.services.finance_helper import SaleFinanceHelper
from app.modules.workflow.domain.exceptions import WorkflowRuleViolationError


class PaymentService:
    @staticmethod
    async def register_payment(
        db: AsyncSession,
        contract_id: UUID,
        payment_id: UUID,
        data: PaymentRegister,
        *,
        user_id: UUID | None,
    ) -> tuple[Payment, Receipt]:
        contract = await SaleFinanceHelper.get_contract_with_payments(db, contract_id)
        if not contract:
            raise WorkflowRuleViolationError('Contrato não encontrado')
        if contract.status == 'cancelled':
            raise WorkflowRuleViolationError('Contrato cancelado')

        payment = next((p for p in contract.payments if p.id == payment_id), None)
        if not payment or payment.deleted_at is not None:
            raise WorkflowRuleViolationError('Prestação não encontrada')
        if payment.status == 'paid':
            raise WorkflowRuleViolationError('Prestação já está paga')
        if payment.status == 'cancelled':
            raise WorkflowRuleViolationError('Prestação cancelada')

        amount_paid = Decimal(str(data.amount_paid))
        if amount_paid <= 0:
            raise WorkflowRuleViolationError('Valor pago deve ser maior que zero')
        if amount_paid < payment.amount_due:
            raise WorkflowRuleViolationError('Valor pago inferior ao valor em dívida da prestação')

        now = datetime.now(UTC)
        payment.amount_paid = amount_paid
        payment.paid_at = now
        payment.status = 'paid'
        payment.payment_method = data.payment_method
        payment.bank_reference = data.bank_reference
        if data.notes:
            payment.notes = data.notes

        receipt = Receipt(
            receipt_number=await SaleFinanceHelper.next_receipt_number(db),
            payment_id=payment.id,
            issued_by_id=user_id,
            issued_at=now,
            amount=amount_paid,
            status='issued',
        )
        db.add(receipt)
        await db.flush()
        await AuditService.log(
            db,
            user_id=user_id,
            action='payment.pay',
            entity_name='payment',
            entity_id=payment.id,
            new_values={
                'amount_paid': str(amount_paid),
                'installment_number': payment.installment_number,
                'contract_id': str(contract_id),
            },
        )
        await AuditService.log(
            db,
            user_id=user_id,
            action='receipt.issue',
            entity_name='receipt',
            entity_id=receipt.id,
            new_values={
                'receipt_number': receipt.receipt_number,
                'amount': str(amount_paid),
                'payment_id': str(payment.id),
            },
        )
        await db.refresh(payment)
        return payment, receipt
