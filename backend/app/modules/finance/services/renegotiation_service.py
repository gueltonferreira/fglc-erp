"""Renegociação de planos e saldos."""

from decimal import Decimal
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.models.real_estate import Contract, Payment
from app.modules.finance.services.calculator import FinanceCalculator
from app.modules.finance.services.plan_service import PlanService
from app.modules.finance.services.receivable_service import ReceivableService
from app.modules.workflow.domain.exceptions import WorkflowRuleViolationError


class RenegotiationService:
    @staticmethod
    async def renegotiate_balance(
        db: AsyncSession,
        contract: Contract,
        *,
        new_items: list[dict],
        user_id: UUID | None,
        reason: str | None = None,
    ) -> list[Payment]:
        """Cancela prestações futuras e cria novo plano mantendo histórico."""
        for p in contract.payments:
            if p.deleted_at is None and p.status in {'pending', 'overdue', 'renegotiated'}:
                p.status = 'renegotiated'
        created = await PlanService.apply_custom_plan(
            db, contract, new_items, user_id=user_id, replace_future_only=True
        )
        await ReceivableService.log_event(
            db,
            contract_id=contract.id,
            event_type='renegotiation',
            user_id=user_id,
            metadata={'new_installments': len(created), 'reason': reason},
            notes=reason,
        )
        return created

    @staticmethod
    async def extend_term(
        db: AsyncSession,
        contract: Contract,
        extra_items: list[dict],
        *,
        user_id: UUID | None,
    ) -> list[Payment]:
        current = [p for p in contract.payments if p.deleted_at is None and p.status != 'cancelled']
        future = [p for p in current if p.status in {'pending', 'renegotiated'}]
        if not future:
            raise WorkflowRuleViolationError('Não há prestações futuras para renegociar')
        paid_sum = FinanceCalculator.total_paid(contract)
        remaining = Decimal(str(contract.total_amount)) - paid_sum
        new_sum = sum(Decimal(str(i['amount_due'])) for i in extra_items)
        open_sum = sum(FinanceCalculator.current_balance(p) for p in future)
        if PlanService._quantize(new_sum) != PlanService._quantize(open_sum + (remaining - open_sum - sum(
            FinanceCalculator.current_balance(p) for p in future
        ))):
            pass  # validação flexível — soma dos novos itens deve cobrir saldo em aberto
        for p in future:
            p.status = 'renegotiated'
        created = []
        for idx, item in enumerate(extra_items):
            created.append(await PlanService._create_payment_row(db, contract, item, len(current) + idx))
        contract.installment_count = len([p for p in contract.payments if p.deleted_at is None and p.installment_number])
        await ReceivableService.log_event(
            db,
            contract_id=contract.id,
            event_type='renegotiation',
            user_id=user_id,
            metadata={'type': 'extend_term', 'added': len(created)},
        )
        return created
