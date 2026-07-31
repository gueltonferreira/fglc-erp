"""Constants for settlement obligations module."""

SETTLEMENT_STATUS_PENDING = 'pending'
SETTLEMENT_STATUS_PARTIAL = 'partial'
SETTLEMENT_STATUS_PAID = 'paid'
SETTLEMENT_STATUS_OVERDUE = 'overdue'
SETTLEMENT_STATUS_WAIVED = 'waived'

SETTLEMENT_STATUSES: dict[str, str] = {
    SETTLEMENT_STATUS_PENDING: 'Pendente',
    SETTLEMENT_STATUS_PARTIAL: 'Parcial',
    SETTLEMENT_STATUS_PAID: 'Pago',
    SETTLEMENT_STATUS_OVERDUE: 'Em atraso',
    SETTLEMENT_STATUS_WAIVED: 'Dispensado',
}

DEFAULT_DUE_DAYS = 30

ALLOWED_ATTACHMENT_EXTENSIONS = frozenset({'.pdf', '.png', '.jpg', '.jpeg'})
ALLOWED_ATTACHMENT_MIME = frozenset({
    'application/pdf',
    'image/png',
    'image/jpeg',
})

MAX_ATTACHMENT_BYTES = 10 * 1024 * 1024

PAYMENT_METHODS: dict[str, str] = {
    'numerario': 'Numerário',
    'transferencia': 'Transferência',
    'cheque': 'Cheque',
    'multibanco': 'Multibanco',
    'outro': 'Outro',
}
