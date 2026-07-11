from datetime import date
from decimal import Decimal, ROUND_HALF_UP

from app.models.real_estate import Contract, Development, Payment
from app.modules.finance.constants import DEFAULT_FINANCE_CONFIG, LATE_PENALTY_RATE


class InterestEngine:
    @staticmethod
    def _quantize(value: Decimal) -> Decimal:
        return value.quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)

    @staticmethod
    def resolve_config(development: Development | None) -> dict:
        base = dict(DEFAULT_FINANCE_CONFIG)
        if development and development.finance_config:
            base.update(development.finance_config)
        return base

    @staticmethod
    def days_overdue(payment: Payment, as_of: date | None = None) -> int:
        if payment.status in {'paid', 'cancelled', 'refunded'}:
            return 0
        reference = as_of or date.today()
        if payment.due_date >= reference:
            return 0
        return (reference - payment.due_date).days

    @staticmethod
    def calculate_penalty(
        principal: Decimal,
        payment: Payment,
        config: dict,
        *,
        as_of: date | None = None,
    ) -> Decimal:
        days = InterestEngine.days_overdue(payment, as_of)
        if days <= 0:
            return Decimal('0')
        penalty_type = config.get('penalty_type', 'percent')
        if penalty_type == 'fixed':
            return InterestEngine._quantize(Decimal(str(config.get('penalty_fixed_amount', '0'))))
        rate = Decimal(str(config.get('penalty_rate', LATE_PENALTY_RATE)))
        return InterestEngine._quantize(principal * rate)

    @staticmethod
    def calculate_interest(
        principal: Decimal,
        payment: Payment,
        config: dict,
        *,
        as_of: date | None = None,
    ) -> Decimal:
        days = InterestEngine.days_overdue(payment, as_of)
        if days <= 0:
            return Decimal('0')
        rate = Decimal(str(config.get('interest_rate', '0')))
        if rate <= 0:
            return Decimal('0')
        interest_type = config.get('interest_type', 'simple')
        if interest_type == 'compound':
            daily = rate / Decimal('365')
            factor = (Decimal('1') + daily) ** days
            return InterestEngine._quantize(principal * (factor - Decimal('1')))
        if interest_type == 'daily':
            return InterestEngine._quantize(principal * rate * Decimal(days))
        if interest_type == 'monthly':
            months = Decimal(days) / Decimal('30')
            return InterestEngine._quantize(principal * rate * months)
        # simple
        months = Decimal(days) / Decimal('30')
        return InterestEngine._quantize(principal * rate * months)

    @staticmethod
    def accrue_for_payment(
        payment: Payment,
        development: Development | None,
        *,
        as_of: date | None = None,
    ) -> tuple[Decimal, Decimal]:
        """Retorna (juros, multa) calculados para o saldo principal em aberto."""
        if payment.status in {'paid', 'cancelled', 'refunded'}:
            return Decimal('0'), Decimal('0')
        config = InterestEngine.resolve_config(development)
        principal_open = max(
            Decimal(str(payment.original_amount or payment.amount_due))
            - Decimal(str(payment.amount_paid or 0)),
            Decimal('0'),
        )
        if principal_open <= 0:
            return Decimal('0'), Decimal('0')
        interest = InterestEngine.calculate_interest(principal_open, payment, config, as_of=as_of)
        penalty = InterestEngine.calculate_penalty(principal_open, payment, config, as_of=as_of)
        return interest, penalty

    @staticmethod
    async def get_development_for_contract(contract: Contract, db) -> Development | None:
        from app.models.real_estate import Development, Lot

        if not contract.lot_id:
            return None
        lot_row = await db.get(Lot, contract.lot_id)
        if not lot_row or lot_row.deleted_at is not None:
            return None
        return await db.get(Development, lot_row.development_id)
