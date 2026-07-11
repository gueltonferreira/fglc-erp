from decimal import Decimal

LATE_PENALTY_RATE = Decimal('0.15')
MAX_INSTALLMENTS = 120
MIN_INSTALLMENTS = 1
CASH_PAYMENT_METHOD = 'numerario'

# Estados de prestação (DB em inglês, labels em PT)
PAYMENT_STATUSES = frozenset({
    'pending',
    'partial',
    'overdue',
    'renegotiated',
    'paid',
    'cancelled',
    'refunded',
})

PAYMENT_STATUS_LABELS: dict[str, str] = {
    'pending': 'Pendente',
    'partial': 'Parcial',
    'overdue': 'Vencida',
    'renegotiated': 'Renegociada',
    'paid': 'Liquidada',
    'cancelled': 'Cancelada',
    'refunded': 'Estornada',
}

OPEN_PAYMENT_STATUSES = frozenset({'pending', 'partial', 'overdue', 'renegotiated'})
OPEN_RECEIVABLE_STATUSES = frozenset({'open', 'partial'})

ALLOCATION_TYPES = frozenset({'penalty', 'interest', 'principal', 'discount'})

PLAN_FREQUENCIES = frozenset({
    'monthly',
    'biweekly',
    'weekly',
    'quarterly',
    'semiannual',
    'annual',
    'custom',
})

DEFAULT_FINANCE_CONFIG: dict = {
    'interest_type': 'simple',
    'interest_rate': '0',
    'penalty_type': 'percent',
    'penalty_rate': str(LATE_PENALTY_RATE),
    'penalty_fixed_amount': '0',
}
