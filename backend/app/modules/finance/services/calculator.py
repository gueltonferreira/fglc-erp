from datetime import date
from decimal import Decimal, ROUND_HALF_UP

from app.models.real_estate import Contract, Payment
from app.modules.finance.constants import LATE_PENALTY_RATE, OPEN_PAYMENT_STATUSES


class FinanceCalculator:
    @staticmethod
    def _quantize(value: Decimal) -> Decimal:
        return value.quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)

    @staticmethod
    def is_down_payment(installment_number: int | None) -> bool:
        return installment_number is None

    @staticmethod
    def is_overdue(payment: Payment, as_of: date | None = None) -> bool:
        if payment.status in {'paid', 'cancelled', 'refunded'}:
            return False
        reference = as_of or date.today()
        return payment.due_date < reference

    @staticmethod
    def calculate_penalty(
        amount_due: Decimal,
        due_date: date,
        *,
        as_of: date | None = None,
        rate: Decimal = LATE_PENALTY_RATE,
    ) -> Decimal:
        reference = as_of or date.today()
        if due_date >= reference:
            return Decimal('0')
        return FinanceCalculator._quantize(amount_due * rate)

    @staticmethod
    def penalty_for_payment(payment: Payment, as_of: date | None = None) -> Decimal:
        if payment.status in {'paid', 'cancelled', 'refunded'}:
            return Decimal('0')
        return Decimal(str(payment.penalty_amount or 0))

    @staticmethod
    def interest_for_payment(payment: Payment) -> Decimal:
        if payment.status in {'paid', 'cancelled', 'refunded'}:
            return Decimal('0')
        return Decimal(str(payment.accrued_interest or 0))

    @staticmethod
    def discount_for_payment(payment: Payment) -> Decimal:
        return Decimal(str(payment.discount_amount or 0))

    @staticmethod
    def _principal_original(payment: Payment) -> Decimal:
        return Decimal(str(getattr(payment, 'original_amount', None) or payment.amount_due))

    @staticmethod
    def current_balance(payment: Payment, as_of: date | None = None) -> Decimal:
        if payment.status in {'paid', 'cancelled', 'refunded'}:
            return Decimal('0')
        principal = max(
            FinanceCalculator._principal_original(payment) - Decimal(str(payment.amount_paid or 0)),
            Decimal('0'),
        )
        penalty = FinanceCalculator.penalty_for_payment(payment, as_of=as_of)
        interest = FinanceCalculator.interest_for_payment(payment)
        discount = FinanceCalculator.discount_for_payment(payment)
        return max(FinanceCalculator._quantize(principal + penalty + interest - discount), Decimal('0'))

    @staticmethod
    def amount_owed(payment: Payment, as_of: date | None = None) -> Decimal:
        return FinanceCalculator.current_balance(payment, as_of=as_of)

    @staticmethod
    def sync_payment_balance(payment: Payment, as_of: date | None = None) -> None:
        payment.current_balance = FinanceCalculator.current_balance(payment, as_of=as_of)

    @staticmethod
    def total_penalties(contract: Contract, as_of: date | None = None) -> Decimal:
        total = Decimal('0')
        for payment in contract.payments:
            if payment.deleted_at is not None or payment.status in {'cancelled', 'refunded'}:
                continue
            total += FinanceCalculator.penalty_for_payment(payment, as_of=as_of)
        return FinanceCalculator._quantize(total)

    @staticmethod
    def total_interest(contract: Contract) -> Decimal:
        total = Decimal('0')
        for payment in contract.payments:
            if payment.deleted_at is not None or payment.status in {'cancelled', 'refunded'}:
                continue
            total += FinanceCalculator.interest_for_payment(payment)
        return FinanceCalculator._quantize(total)

    @staticmethod
    def total_outstanding(contract: Contract, as_of: date | None = None) -> Decimal:
        total = Decimal('0')
        for payment in contract.payments:
            if payment.deleted_at is not None:
                continue
            total += FinanceCalculator.current_balance(payment, as_of=as_of)
        return FinanceCalculator._quantize(total)

    @staticmethod
    def total_paid(contract: Contract) -> Decimal:
        return sum(
            (
                Decimal(str(p.amount_paid))
                for p in contract.payments
                if p.deleted_at is None and p.status in {'paid', 'partial'}
            ),
            Decimal('0'),
        )

    @staticmethod
    def has_installment_schedule(contract: Contract) -> bool:
        return any(
            p.installment_number is not None and p.installment_number >= 1
            for p in contract.payments
            if p.deleted_at is None
        )

    @staticmethod
    def is_fully_paid(contract: Contract, as_of: date | None = None) -> bool:
        active = [
            p
            for p in contract.payments
            if p.deleted_at is None and p.status not in {'cancelled', 'refunded'}
        ]
        if not active:
            return False
        if (
            getattr(contract, 'sale_modality', None) == 'installment'
            and not FinanceCalculator.has_installment_schedule(contract)
        ):
            return False
        if any(p.status in OPEN_PAYMENT_STATUSES for p in active):
            return False
        return FinanceCalculator.total_outstanding(contract, as_of=as_of) <= Decimal('0')

    @staticmethod
    def is_down_payment_paid(contract: Contract) -> bool:
        for payment in contract.payments:
            if payment.deleted_at is not None:
                continue
            if FinanceCalculator.is_down_payment(payment.installment_number):
                return payment.status == 'paid' and Decimal(str(payment.amount_paid)) >= FinanceCalculator._principal_original(payment)
        return False

    @staticmethod
    def overdue_count(contract: Contract, as_of: date | None = None) -> int:
        return sum(
            1
            for p in contract.payments
            if p.deleted_at is None
            and p.status in OPEN_PAYMENT_STATUSES
            and FinanceCalculator.is_overdue(p, as_of)
        )

    @staticmethod
    def open_payments(contract: Contract) -> list[Payment]:
        return sorted(
            [
                p
                for p in contract.payments
                if p.deleted_at is None and p.status in OPEN_PAYMENT_STATUSES
            ],
            key=lambda p: (p.sort_order, p.installment_number is not None, p.installment_number or 0, p.due_date),
        )
