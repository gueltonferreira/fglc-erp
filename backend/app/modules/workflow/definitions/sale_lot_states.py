from enum import StrEnum


class SaleLotState(StrEnum):
    LEAD = 'lead'
    QUALIFIED = 'qualified'
    VISIT_SCHEDULED = 'visit_scheduled'
    RESERVATION = 'reservation'
    ENTRADA_RECEBIDA = 'entrada_recebida'
    CONTRACT_SIGNED = 'contract_signed'
    IN_PAYMENT = 'in_payment'
    PAID_OFF = 'paid_off'
    LOT_DELIVERED = 'lot_delivered'
    DUAT_ISSUED = 'duat_issued'
    COMPLETED = 'completed'
    CANCELLED = 'cancelled'


SALE_LOT_LABELS: dict[str, str] = {
    SaleLotState.LEAD: 'Lead',
    SaleLotState.QUALIFIED: 'Qualificado',
    SaleLotState.VISIT_SCHEDULED: 'Visita Agendada',
    SaleLotState.RESERVATION: 'Reserva',
    SaleLotState.ENTRADA_RECEBIDA: 'Entrada Recebida',
    SaleLotState.CONTRACT_SIGNED: 'Contrato Assinado',
    SaleLotState.IN_PAYMENT: 'Em Pagamento',
    SaleLotState.PAID_OFF: 'Quitado',
    SaleLotState.LOT_DELIVERED: 'Lote Entregue',
    SaleLotState.DUAT_ISSUED: 'DUAT Emitido',
    SaleLotState.COMPLETED: 'Concluído',
    SaleLotState.CANCELLED: 'Cancelado',
}

SALE_LOT_MAIN_PATH: list[str] = [
    SaleLotState.LEAD,
    SaleLotState.QUALIFIED,
    SaleLotState.VISIT_SCHEDULED,
    SaleLotState.RESERVATION,
    SaleLotState.ENTRADA_RECEBIDA,
    SaleLotState.CONTRACT_SIGNED,
    SaleLotState.IN_PAYMENT,
    SaleLotState.PAID_OFF,
    SaleLotState.LOT_DELIVERED,
    SaleLotState.DUAT_ISSUED,
    SaleLotState.COMPLETED,
]

SALE_LOT_TERMINAL_STATES: frozenset[str] = frozenset({
    SaleLotState.COMPLETED,
    SaleLotState.CANCELLED,
})

SALE_LOT_FINANCIAL_STATES: frozenset[str] = frozenset({
    SaleLotState.ENTRADA_RECEBIDA,
    SaleLotState.CONTRACT_SIGNED,
    SaleLotState.IN_PAYMENT,
    SaleLotState.PAID_OFF,
})
