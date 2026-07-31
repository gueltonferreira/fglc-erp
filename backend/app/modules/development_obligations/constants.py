"""Constants for development financial obligations."""

OBLIGATION_STATUS_ACTIVE = 'active'
OBLIGATION_STATUS_INACTIVE = 'inactive'

OBLIGATION_STATUSES: dict[str, str] = {
    OBLIGATION_STATUS_ACTIVE: 'Activo',
    OBLIGATION_STATUS_INACTIVE: 'Inactivo',
}

CALCULATION_RULE_FIXED_PER_SOLD_LOT = 'fixed_per_sold_lot'

CALCULATION_RULE_TYPES: dict[str, str] = {
    CALCULATION_RULE_FIXED_PER_SOLD_LOT: 'Valor fixo por lote vendido',
}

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
