from decimal import Decimal
from uuid import UUID

from sqlalchemy import func, select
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
        from app.core.sequence import allocate_yearly_code

        return await allocate_yearly_code(
            db,
            table='contracts',
            column='contract_number',
            code_prefix='CT',
            lock_namespace=1,
        )

    @staticmethod
    async def next_payment_number(db: AsyncSession) -> str:
        from app.core.sequence import allocate_yearly_code

        return await allocate_yearly_code(
            db,
            table='payments',
            column='payment_number',
            code_prefix='PG',
            lock_namespace=5,
        )

    @staticmethod
    async def next_receipt_number(db: AsyncSession) -> str:
        from app.core.sequence import allocate_yearly_code

        return await allocate_yearly_code(
            db,
            table='receipts',
            column='receipt_number',
            code_prefix='RC',
            lock_namespace=2,
        )
