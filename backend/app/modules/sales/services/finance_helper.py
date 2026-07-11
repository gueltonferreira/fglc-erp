from decimal import Decimal
from uuid import UUID

from sqlalchemy import func, select, text
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.real_estate import Contract, Payment, Receipt
from app.modules.finance.services.calculator import FinanceCalculator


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
        return FinanceCalculator.total_paid(contract)

    @staticmethod
    def total_outstanding(contract: Contract) -> Decimal:
        return FinanceCalculator.total_outstanding(contract)

    @staticmethod
    def total_penalties(contract: Contract) -> Decimal:
        return FinanceCalculator.total_penalties(contract)

    @staticmethod
    def is_down_payment_paid(contract: Contract) -> bool:
        return FinanceCalculator.is_down_payment_paid(contract)

    @staticmethod
    def is_fully_paid(contract: Contract) -> bool:
        return FinanceCalculator.is_fully_paid(contract)

    @staticmethod
    async def next_contract_number(db: AsyncSession) -> str:
        from datetime import UTC, datetime

        year = datetime.now(UTC).year
        await db.execute(text('SELECT pg_advisory_xact_lock(:key)'), {'key': int(f'1{year}')})
        prefix = f'CT-{year}-'
        regex = f'^CT-{year}-([0-9]+)$'
        max_seq = (
            await db.execute(
                text(
                    """
                    SELECT COALESCE(
                        MAX(CAST(regexp_replace(contract_number, :regex, '\\1') AS INTEGER)),
                        0
                    )
                    FROM contracts
                    WHERE contract_number ~ :regex
                    """
                ),
                {'regex': regex},
            )
        ).scalar_one()
        return f'{prefix}{(max_seq + 1):04d}'

    @staticmethod
    async def next_payment_number(db: AsyncSession) -> str:
        from datetime import UTC, datetime

        year = datetime.now(UTC).year
        await db.execute(text('SELECT pg_advisory_xact_lock(:key)'), {'key': int(year)})

        regex = f'^PG-{year}-([0-9]+)$'
        max_seq = (
            await db.execute(
                text(
                    """
                    SELECT COALESCE(
                        MAX(CAST(regexp_replace(payment_number, :regex, '\\1') AS INTEGER)),
                        0
                    )
                    FROM payments
                    WHERE payment_number ~ :regex
                    """
                ),
                {'regex': regex},
            )
        ).scalar_one()

        prefix = f'PG-{year}-'
        return f'{prefix}{(max_seq + 1):04d}'

    @staticmethod
    async def next_receipt_number(db: AsyncSession) -> str:
        from datetime import UTC, datetime

        year = datetime.now(UTC).year
        await db.execute(text('SELECT pg_advisory_xact_lock(:key)'), {'key': int(f'2{year}')})
        regex = f'^RC-{year}-([0-9]+)$'
        max_seq = (
            await db.execute(
                text(
                    """
                    SELECT COALESCE(
                        MAX(CAST(regexp_replace(receipt_number, :regex, '\\1') AS INTEGER)),
                        0
                    )
                    FROM receipts
                    WHERE receipt_number ~ :regex
                    """
                ),
                {'regex': regex},
            )
        ).scalar_one()
        prefix = f'RC-{year}-'
        return f'{prefix}{(max_seq + 1):04d}'
