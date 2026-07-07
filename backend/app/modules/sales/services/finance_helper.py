from decimal import Decimal
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.real_estate import Contract, Payment, Receipt


class SaleFinanceHelper:
    """Utilitários financeiros partilhados entre serviços e guards."""

    DOWN_PAYMENT_INSTALLMENT = None

    @staticmethod
    async def get_contract_by_workflow(
        db: AsyncSession, workflow_instance_id: UUID
    ) -> Contract | None:
        result = await db.execute(
            select(Contract)
            .options(selectinload(Contract.payments))
            .where(
                Contract.workflow_instance_id == workflow_instance_id,
                Contract.deleted_at.is_(None),
            )
        )
        return result.scalar_one_or_none()

    @staticmethod
    async def get_contract_with_payments(
        db: AsyncSession, contract_id: UUID
    ) -> Contract | None:
        result = await db.execute(
            select(Contract)
            .options(selectinload(Contract.payments))
            .where(Contract.id == contract_id, Contract.deleted_at.is_(None))
        )
        return result.scalar_one_or_none()

    @staticmethod
    def total_paid(contract: Contract) -> Decimal:
        return sum(
            (p.amount_paid for p in contract.payments if p.deleted_at is None and p.status == 'paid'),
            Decimal('0'),
        )

    @staticmethod
    def is_down_payment_paid(contract: Contract) -> bool:
        for payment in contract.payments:
            if payment.deleted_at is not None:
                continue
            if payment.installment_number == SaleFinanceHelper.DOWN_PAYMENT_INSTALLMENT:
                return payment.status == 'paid' and payment.amount_paid >= payment.amount_due
        return False

    @staticmethod
    def is_fully_paid(contract: Contract) -> bool:
        active_payments = [p for p in contract.payments if p.deleted_at is None and p.status != 'cancelled']
        if not active_payments:
            return False
        total_due = sum(p.amount_due for p in active_payments)
        total_paid = sum(p.amount_paid for p in active_payments if p.status == 'paid')
        return total_paid >= total_due and all(p.status == 'paid' for p in active_payments)

    @staticmethod
    async def next_contract_number(db: AsyncSession) -> str:
        from datetime import UTC, datetime

        year = datetime.now(UTC).year
        prefix = f'CT-{year}-'
        count = (
            await db.execute(
                select(func.count())
                .select_from(Contract)
                .where(Contract.contract_number.like(f'{prefix}%'))
            )
        ).scalar_one()
        return f'{prefix}{count + 1:04d}'

    @staticmethod
    async def next_payment_number(db: AsyncSession) -> str:
        from datetime import UTC, datetime

        year = datetime.now(UTC).year
        prefix = f'PG-{year}-'
        count = (
            await db.execute(
                select(func.count())
                .select_from(Payment)
                .where(Payment.payment_number.like(f'{prefix}%'))
            )
        ).scalar_one()
        return f'{prefix}{count + 1:04d}'

    @staticmethod
    async def next_receipt_number(db: AsyncSession) -> str:
        from datetime import UTC, datetime

        year = datetime.now(UTC).year
        prefix = f'RC-{year}-'
        count = (
            await db.execute(
                select(func.count())
                .select_from(Receipt)
                .where(Receipt.receipt_number.like(f'{prefix}%'))
            )
        ).scalar_one()
        return f'{prefix}{count + 1:04d}'
