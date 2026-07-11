from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.real_estate import Contract, Payment
from app.modules.finance.schemas.dashboard import FinanceDashboardResponse, ModalityBreakdown
from app.modules.finance.services.calculator import FinanceCalculator


class FinanceDashboardService:
    @staticmethod
    async def get_dashboard(db: AsyncSession) -> FinanceDashboardResponse:
        active_contracts = (
            await db.execute(
                select(func.coalesce(func.sum(Contract.total_amount), 0)).where(
                    Contract.deleted_at.is_(None),
                    Contract.status.in_(('draft', 'signed', 'active', 'paid_off')),
                )
            )
        ).scalar_one()

        received = (
            await db.execute(
                select(func.coalesce(func.sum(Payment.amount_paid), 0)).where(
                    Payment.deleted_at.is_(None),
                    Payment.status.in_(('paid', 'partial')),
                )
            )
        ).scalar_one()

        contracts = (
            await db.execute(
                select(Contract)
                .options(selectinload(Contract.payments))
                .where(
                    Contract.deleted_at.is_(None),
                    Contract.status.in_(('signed', 'active')),
                )
            )
        ).scalars().all()

        outstanding = Decimal('0')
        penalties = Decimal('0')
        overdue_count = 0
        for contract in contracts:
            outstanding += FinanceCalculator.total_outstanding(contract)
            penalties += FinanceCalculator.total_penalties(contract)
            overdue_count += FinanceCalculator.overdue_count(contract)

        modality_rows = (
            await db.execute(
                select(
                    Contract.sale_modality,
                    func.count(),
                    func.coalesce(func.sum(Contract.total_amount), 0),
                )
                .where(Contract.deleted_at.is_(None), Contract.status != 'cancelled')
                .group_by(Contract.sale_modality)
            )
        ).all()

        return FinanceDashboardResponse(
            total_contracted=Decimal(str(active_contracts)),
            total_received=Decimal(str(received)),
            total_outstanding=outstanding,
            total_penalties=penalties,
            overdue_installments_count=overdue_count,
            active_contracts_count=len(contracts),
            by_modality=[
                ModalityBreakdown(
                    modality=row[0],
                    count=row[1],
                    total_amount=Decimal(str(row[2])),
                )
                for row in modality_rows
            ],
        )
