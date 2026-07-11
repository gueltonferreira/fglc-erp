"""Caminhos oficiais do workflow comercial de venda de lote."""
from __future__ import annotations

from typing import TYPE_CHECKING

from app.modules.workflow.definitions.sale_lot_states import SaleLotState

if TYPE_CHECKING:
    from app.models.real_estate import Contract
    from app.models.workflow import WorkflowInstance

PAYMENT_PATH_PARTIAL = 'partial'
PAYMENT_PATH_FULL_CASH = 'full_cash'

PAYMENT_PATH_KEY = 'payment_path'

# Fluxo 1 — pagamento parcial (inalterado)
SALE_LOT_PARTIAL_PATH: list[str] = [
    SaleLotState.LEAD,
    SaleLotState.VISIT_SCHEDULED,
    SaleLotState.VISIT_COMPLETED,
    SaleLotState.QUALIFIED,
    SaleLotState.RESERVATION,
    SaleLotState.ENTRADA_RECEBIDA,
    SaleLotState.CONTRACT_SIGNED,
    SaleLotState.PAYMENT_PLAN,
    SaleLotState.IN_PAYMENT,
    SaleLotState.PAID_OFF,
    SaleLotState.LOT_DELIVERED,
    SaleLotState.DOCUMENTATION,
    SaleLotState.COMPLETED,
]

# Fluxo 2 — pagamento total na reserva
SALE_LOT_FULL_CASH_PATH: list[str] = [
    SaleLotState.LEAD,
    SaleLotState.VISIT_SCHEDULED,
    SaleLotState.VISIT_COMPLETED,
    SaleLotState.QUALIFIED,
    SaleLotState.RESERVATION,
    SaleLotState.PAID_OFF,
    SaleLotState.CONTRACT_SIGNED,
    SaleLotState.LOT_DELIVERED,
    SaleLotState.DOCUMENTATION,
    SaleLotState.COMPLETED,
]

PARTIAL_ONLY_STATES = frozenset({
    SaleLotState.ENTRADA_RECEBIDA,
    SaleLotState.PAYMENT_PLAN,
    SaleLotState.IN_PAYMENT,
})

RESERVATION_ACTION_LABELS: dict[str, str] = {
    PAYMENT_PATH_PARTIAL: 'Receber Entrada',
    PAYMENT_PATH_FULL_CASH: 'Quitação',
}


def resolve_payment_path(
    instance: WorkflowInstance,
    contract: Contract | None = None,
) -> str:
    """Resolve o caminho activo — persistido em context_json ou inferido do contrato."""
    ctx = getattr(instance, 'context_json', None) or {}
    if not isinstance(ctx, dict):
        ctx = {}
    stored = ctx.get(PAYMENT_PATH_KEY)
    if stored in {PAYMENT_PATH_PARTIAL, PAYMENT_PATH_FULL_CASH}:
        return stored

    if contract and contract.sale_modality == 'cash':
        return PAYMENT_PATH_FULL_CASH

    return PAYMENT_PATH_PARTIAL


def persist_payment_path(instance: WorkflowInstance, payment_path: str) -> None:
    ctx = dict(instance.context_json or {})
    ctx[PAYMENT_PATH_KEY] = payment_path
    instance.context_json = ctx


def workflow_path(payment_path: str) -> list[str]:
    if payment_path == PAYMENT_PATH_FULL_CASH:
        return SALE_LOT_FULL_CASH_PATH
    return SALE_LOT_PARTIAL_PATH


def next_state_for_path(current: str, payment_path: str = PAYMENT_PATH_PARTIAL) -> str | None:
    from app.modules.workflow.definitions.sale_lot_states import SALE_LOT_TERMINAL_STATES

    if current in SALE_LOT_TERMINAL_STATES:
        return None
    path = workflow_path(payment_path)
    try:
        index = path.index(current)
    except ValueError:
        return None
    if index + 1 >= len(path):
        return None
    return path[index + 1]


def is_full_cash_path(payment_path: str) -> bool:
    return payment_path == PAYMENT_PATH_FULL_CASH


def is_partial_only_state(state: str) -> bool:
    return state in PARTIAL_ONLY_STATES


def branch_allowed_targets(state: str) -> frozenset[str]:
    """Transições válidas quando há ramificação entre caminhos."""
    extra: dict[str, set[str]] = {
        SaleLotState.RESERVATION: {SaleLotState.ENTRADA_RECEBIDA, SaleLotState.PAID_OFF},
        SaleLotState.PAID_OFF: {SaleLotState.LOT_DELIVERED, SaleLotState.CONTRACT_SIGNED},
        SaleLotState.CONTRACT_SIGNED: {SaleLotState.PAYMENT_PLAN, SaleLotState.LOT_DELIVERED},
    }
    return frozenset(extra.get(state, set()))
