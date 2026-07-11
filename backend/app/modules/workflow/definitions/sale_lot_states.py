from enum import StrEnum


class SaleLotState(StrEnum):
    LEAD = 'lead'
    VISIT_SCHEDULED = 'visit_scheduled'
    VISIT_COMPLETED = 'visit_completed'
    QUALIFIED = 'qualified'
    RESERVATION = 'reservation'
    ENTRADA_RECEBIDA = 'entrada_recebida'
    CONTRACT_SIGNED = 'contract_signed'
    PAYMENT_PLAN = 'payment_plan'
    IN_PAYMENT = 'in_payment'
    PAID_OFF = 'paid_off'
    LOT_DELIVERED = 'lot_delivered'
    DOCUMENTATION = 'documentation'
    COMPLETED = 'completed'
    CANCELLED = 'cancelled'


SALE_LOT_LABELS: dict[str, str] = {
    SaleLotState.LEAD: 'Lead',
    SaleLotState.VISIT_SCHEDULED: 'Visita Agendada',
    SaleLotState.VISIT_COMPLETED: 'Visita Realizada',
    SaleLotState.QUALIFIED: 'Qualificado',
    SaleLotState.RESERVATION: 'Reserva',
    SaleLotState.ENTRADA_RECEBIDA: 'Entrada',
    SaleLotState.CONTRACT_SIGNED: 'Contrato',
    SaleLotState.PAYMENT_PLAN: 'Plano de Pagamentos',
    SaleLotState.IN_PAYMENT: 'Pagamentos',
    SaleLotState.PAID_OFF: 'Quitação',
    SaleLotState.LOT_DELIVERED: 'Entrega do Lote',
    SaleLotState.DOCUMENTATION: 'Documentação',
    SaleLotState.COMPLETED: 'Concluído',
    SaleLotState.CANCELLED: 'Cancelado',
}

from app.modules.workflow.domain.sale_lot_paths import (
    PAYMENT_PATH_PARTIAL,
    RESERVATION_ACTION_LABELS,
    SALE_LOT_PARTIAL_PATH,
    next_state_for_path,
    resolve_payment_path,
)

SALE_LOT_MAIN_PATH: list[str] = SALE_LOT_PARTIAL_PATH

SALE_LOT_TERMINAL_STATES: frozenset[str] = frozenset({
    SaleLotState.COMPLETED,
    SaleLotState.CANCELLED,
})

SALE_LOT_COMMERCIAL_STATES: frozenset[str] = frozenset({
    SaleLotState.LEAD,
    SaleLotState.VISIT_SCHEDULED,
    SaleLotState.VISIT_COMPLETED,
    SaleLotState.QUALIFIED,
    SaleLotState.RESERVATION,
})

SALE_LOT_FINANCIAL_STATES: frozenset[str] = frozenset({
    SaleLotState.ENTRADA_RECEBIDA,
    SaleLotState.CONTRACT_SIGNED,
    SaleLotState.PAYMENT_PLAN,
    SaleLotState.IN_PAYMENT,
    SaleLotState.PAID_OFF,
})

SALE_LOT_LEGAL_STATES: frozenset[str] = frozenset()

SALE_LOT_DELIVERY_STATES: frozenset[str] = frozenset({
    SaleLotState.LOT_DELIVERED,
    SaleLotState.DOCUMENTATION,
    SaleLotState.COMPLETED,
})


def next_state(current: str, payment_path: str = PAYMENT_PATH_PARTIAL) -> str | None:
    return next_state_for_path(current, payment_path)


ADVANCE_ACTION_LABELS: dict[str, str] = {
    SaleLotState.LEAD: 'Agendar Visita',
    SaleLotState.VISIT_SCHEDULED: 'Confirmar Visita',
    SaleLotState.VISIT_COMPLETED: 'Qualificar',
    SaleLotState.QUALIFIED: 'Reservar Lote',
    SaleLotState.RESERVATION: 'Receber Entrada',
    SaleLotState.ENTRADA_RECEBIDA: 'Formalizar Contrato',
    SaleLotState.CONTRACT_SIGNED: 'Gerar Plano de Pagamentos',
    SaleLotState.PAYMENT_PLAN: 'Iniciar Pagamentos',
    SaleLotState.IN_PAYMENT: 'Registar Pagamento / Avançar',
    SaleLotState.PAID_OFF: 'Confirmar Entrega do Lote',
    SaleLotState.LOT_DELIVERED: 'Registar Documentação',
    SaleLotState.DOCUMENTATION: 'Concluir Venda',
}
