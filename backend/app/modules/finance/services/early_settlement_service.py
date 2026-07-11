from decimal import Decimal
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.finance.services.calculator import FinanceCalculator
from app.modules.sales.schemas.finance_inputs import EarlySettlementRequest, PaymentRegister
from app.modules.sales.services.finance_helper import SaleFinanceHelper
from app.modules.sales.services.payment_service import PaymentService
from app.modules.workflow.domain.exceptions import WorkflowRuleViolationError


class EarlySettlementService:
    @staticmethod
    async def settle(
        db: AsyncSession,
        contract_id: UUID,
        data: EarlySettlementRequest,
        *,
        user_id: UUID | None,
    ) -> list[tuple]:
        contract = await SaleFinanceHelper.get_contract_with_payments(db, contract_id)
        if not contract:
            raise WorkflowRuleViolationError('Contrato não encontrado')
        if contract.status == 'cancelled':
            raise WorkflowRuleViolationError('Contrato cancelado')
        if FinanceCalculator.is_fully_paid(contract):
            raise WorkflowRuleViolationError('Contrato já está quitado')

        pending = [
            p
            for p in contract.payments
            if p.deleted_at is None and p.status in {'pending', 'partial', 'overdue'}
        ]
        if not pending:
            raise WorkflowRuleViolationError('Não há prestações pendentes')

        total_owed = sum(FinanceCalculator.amount_owed(p) for p in pending)
        discount = Decimal(str(data.discount_amount))
        if discount > total_owed:
            raise WorkflowRuleViolationError('Desconto excede o saldo em dívida')

        remaining_discount = discount
        results = []
        for index, payment in enumerate(
            sorted(pending, key=lambda p: (p.installment_number is not None, p.installment_number or 0))
        ):
            owed = FinanceCalculator.amount_owed(payment)
            payment_discount = Decimal('0')
            if remaining_discount > 0:
                if index == len(pending) - 1:
                    payment_discount = remaining_discount
                else:
                    payment_discount = min(remaining_discount, owed)
                remaining_discount -= payment_discount
                payment.discount_amount = (payment.discount_amount or Decimal('0')) + payment_discount

            pay_amount = FinanceCalculator.amount_owed(payment)
            if pay_amount <= 0:
                payment.status = 'paid'
                continue

            payment_data = PaymentRegister(
                amount_paid=pay_amount,
                payment_method=data.payment_method,
                bank_reference=data.bank_reference,
                notes=data.notes,
                allow_overpayment=False,
            )
            result = await PaymentService.register_payment(
                db,
                contract_id,
                payment.id,
                payment_data,
                user_id=user_id,
                skip_workflow_check=True,
            )
            results.append(result)

        return results
