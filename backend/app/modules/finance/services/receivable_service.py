from datetime import UTC, datetime
from decimal import Decimal
from uuid import UUID

from sqlalchemy import func, select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.finance_receivables import FinancialEvent, Receivable
from app.models.real_estate import Contract, Payment
from app.modules.finance.constants import OPEN_RECEIVABLE_STATUSES
from app.modules.finance.services.calculator import FinanceCalculator
from app.modules.finance.services.interest_engine import InterestEngine


class ReceivableService:
    @staticmethod
    def total_balance(receivable: Receivable) -> Decimal:
        return FinanceCalculator._quantize(
            Decimal(str(receivable.principal_balance))
            + Decimal(str(receivable.interest_balance))
            + Decimal(str(receivable.penalty_balance))
            - Decimal(str(receivable.discount_amount))
        )

    @staticmethod
    async def _next_reference(db: AsyncSession) -> str:
        year = datetime.now(UTC).year
        await db.execute(text('SELECT pg_advisory_xact_lock(:key)'), {'key': int(f'6{year}')})
        regex = f'^RCV-{year}-([0-9]+)$'
        max_seq = (
            await db.execute(
                text(
                    """
                    SELECT COALESCE(
                        MAX(CAST(regexp_replace(reference_number, :regex, '\\1') AS INTEGER)), 0
                    )
                    FROM receivables WHERE reference_number ~ :regex
                    """
                ),
                {'regex': regex},
            )
        ).scalar_one()
        return f'RCV-{year}-{(max_seq + 1):04d}'

    @staticmethod
    async def sync_for_payment(
        db: AsyncSession,
        contract: Contract,
        payment: Payment,
        *,
        origin: str = 'partial_payment',
    ) -> Receivable | None:
        """Cria ou actualiza cobrança automática quando existe saldo em aberto."""
        balance = FinanceCalculator.current_balance(payment)
        if balance <= Decimal('0'):
            existing = (
                await db.execute(
                    select(Receivable).where(
                        Receivable.payment_id == payment.id,
                        Receivable.deleted_at.is_(None),
                        Receivable.status.in_(tuple(OPEN_RECEIVABLE_STATUSES)),
                    )
                )
            ).scalar_one_or_none()
            if existing:
                existing.status = 'settled'
                existing.settled_at = datetime.now(UTC)
                existing.principal_balance = Decimal('0')
                existing.interest_balance = Decimal('0')
                existing.penalty_balance = Decimal('0')
            return None

        principal = max(
            Decimal(str(payment.original_amount or payment.amount_due))
            - Decimal(str(payment.amount_paid or 0)),
            Decimal('0'),
        )
        receivable = (
            await db.execute(
                select(Receivable).where(
                    Receivable.payment_id == payment.id,
                    Receivable.deleted_at.is_(None),
                    Receivable.status.in_(tuple(OPEN_RECEIVABLE_STATUSES)),
                )
            )
        ).scalar_one_or_none()

        if receivable:
            receivable.principal_balance = principal
            receivable.interest_balance = Decimal(str(payment.accrued_interest or 0))
            receivable.penalty_balance = Decimal(str(payment.penalty_amount or 0))
            receivable.discount_amount = Decimal(str(payment.discount_amount or 0))
            receivable.due_date = payment.due_date
            receivable.status = 'partial' if payment.status == 'partial' else 'open'
            return receivable

        receivable = Receivable(
            reference_number=await ReceivableService._next_reference(db),
            contract_id=contract.id,
            payment_id=payment.id,
            client_id=contract.client_id,
            lot_id=contract.lot_id,
            principal_balance=principal,
            interest_balance=Decimal(str(payment.accrued_interest or 0)),
            penalty_balance=Decimal(str(payment.penalty_amount or 0)),
            discount_amount=Decimal(str(payment.discount_amount or 0)),
            due_date=payment.due_date,
            origin=origin,
            status='partial' if payment.status == 'partial' else 'open',
        )
        db.add(receivable)
        await db.flush()
        return receivable

    @staticmethod
    async def list_open_for_contract(db: AsyncSession, contract_id: UUID) -> list[Receivable]:
        result = await db.execute(
            select(Receivable)
            .where(
                Receivable.contract_id == contract_id,
                Receivable.deleted_at.is_(None),
                Receivable.status.in_(tuple(OPEN_RECEIVABLE_STATUSES)),
            )
            .order_by(Receivable.due_date.asc())
        )
        return list(result.scalars().all())

    @staticmethod
    async def has_open_obligations(db: AsyncSession, contract_id: UUID) -> bool:
        count = (
            await db.execute(
                select(func.count()).select_from(Receivable).where(
                    Receivable.contract_id == contract_id,
                    Receivable.deleted_at.is_(None),
                    Receivable.status.in_(tuple(OPEN_RECEIVABLE_STATUSES)),
                )
            )
        ).scalar_one()
        return count > 0

    @staticmethod
    async def log_event(
        db: AsyncSession,
        *,
        contract_id: UUID,
        event_type: str,
        user_id: UUID | None,
        payment_id: UUID | None = None,
        receivable_id: UUID | None = None,
        receipt_id: UUID | None = None,
        amount: Decimal | None = None,
        metadata: dict | None = None,
        notes: str | None = None,
    ) -> None:
        db.add(
            FinancialEvent(
                contract_id=contract_id,
                payment_id=payment_id,
                receivable_id=receivable_id,
                receipt_id=receipt_id,
                event_type=event_type,
                user_id=user_id,
                amount=amount,
                metadata_json=metadata,
                notes=notes,
            )
        )
        await db.flush()
