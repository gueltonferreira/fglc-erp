"""Validações de ramificação entre fluxo parcial e pagamento total."""
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.workflow import WorkflowInstance
from app.modules.sales.services.finance_helper import SaleFinanceHelper
from app.modules.workflow.definitions.sale_lot_states import SaleLotState
from app.modules.workflow.domain.exceptions import WorkflowRuleViolationError
from app.modules.workflow.domain.sale_lot_paths import (
    PAYMENT_PATH_FULL_CASH,
    PAYMENT_PATH_PARTIAL,
    is_full_cash_path,
    is_partial_only_state,
    next_state_for_path,
    resolve_payment_path,
)
from app.modules.workflow.domain.value_objects import TransitionPayload


class SaleLotPathGuard:
    """Impede transições incompatíveis com o caminho de pagamento escolhido."""

    async def before_transition(
        self,
        db: AsyncSession,
        instance: WorkflowInstance,
        payload: TransitionPayload,
    ) -> None:
        if payload.to_state == SaleLotState.CANCELLED:
            return

        contract = await SaleFinanceHelper.get_contract_by_workflow(db, instance.id)
        payment_path = resolve_payment_path(instance, contract)
        current = instance.current_state
        expected = next_state_for_path(current, payment_path)

        if is_full_cash_path(payment_path) and is_partial_only_state(payload.to_state):
            raise WorkflowRuleViolationError(
                'Pagamento total não utiliza etapas de entrada ou prestações'
            )

        if payment_path == PAYMENT_PATH_PARTIAL and payload.to_state == SaleLotState.PAID_OFF:
            if current == SaleLotState.RESERVATION:
                raise WorkflowRuleViolationError(
                    'Na modalidade parcial registe a entrada antes de avançar'
                )

        if is_full_cash_path(payment_path) and payload.to_state == SaleLotState.ENTRADA_RECEBIDA:
            raise WorkflowRuleViolationError(
                'Pagamento total avança directamente para Quitação'
            )

        if expected and payload.to_state not in {expected, SaleLotState.CANCELLED}:
            if not (
                current == SaleLotState.IN_PAYMENT
                and payload.to_state == SaleLotState.PAID_OFF
                and payment_path == PAYMENT_PATH_PARTIAL
            ):
                raise WorkflowRuleViolationError(
                    f'Transição inválida para o caminho actual — próximo passo esperado: {expected}'
                )
