from decimal import Decimal

from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.crm import Lead
from app.models.real_estate import Client, Contract, Development, Lot, Payment, Reservation
from app.models.user import User
from app.models.workflow import WorkflowInstance
from app.modules.workflow.definitions.registry import WorkflowDefinitionRegistry
from app.modules.workflow.definitions.sale_lot import SALE_LOT_DEFINITION
from app.modules.workflow.definitions.sale_lot_states import SALE_LOT_TERMINAL_STATES
from app.models.post_sale import PostSaleReceipt, PostSaleService, SaleDocumentationItem
from app.modules.post_sale.services.service_manager import PostSaleServiceManager
from app.schemas.dashboard import DashboardStatsResponse, DealStateCount


class DashboardService:
    @staticmethod
    async def get_stats(db: AsyncSession) -> DashboardStatsResponse:
        async def count(model, *filters):
            query = select(func.count()).select_from(model).where(model.deleted_at.is_(None), *filters)
            return (await db.execute(query)).scalar_one()

        deals_query = select(WorkflowInstance.current_state, func.count()).where(
            WorkflowInstance.deleted_at.is_(None),
            or_(
                WorkflowInstance.workflow_type == SALE_LOT_DEFINITION.code,
                WorkflowInstance.workflow_type == 'sale',
            ),
        ).group_by(WorkflowInstance.current_state)
        deals_rows = (await db.execute(deals_query)).all()
        definition = WorkflowDefinitionRegistry.get(SALE_LOT_DEFINITION.code)
        deals_by_state = [
            DealStateCount(
                state=state,
                label=definition.label_for(state),
                count=count,
            )
            for state, count in deals_rows
        ]
        active_deals = sum(
            count for state, count in deals_rows if state not in SALE_LOT_TERMINAL_STATES
        )

        received = (
            await db.execute(
                select(func.coalesce(func.sum(Payment.amount_paid), 0)).where(
                    Payment.deleted_at.is_(None),
                    Payment.status.in_(('paid', 'partial')),
                )
            )
        ).scalar_one()
        pending = (
            await db.execute(
                select(func.coalesce(func.sum(Payment.amount_due - Payment.amount_paid), 0)).where(
                    Payment.deleted_at.is_(None),
                    Payment.status.in_(('pending', 'partial', 'overdue')),
                )
            )
        ).scalar_one()

        post_sale_stats = await PostSaleServiceManager.dashboard_counts(db)
        doc_rows = (
            await db.execute(
                select(SaleDocumentationItem.status, func.count()).where(
                    SaleDocumentationItem.deleted_at.is_(None)
                ).group_by(SaleDocumentationItem.status)
            )
        ).all()
        doc_counts = {status: count for status, count in doc_rows}

        return DashboardStatsResponse(
            developments_count=await count(Development),
            clients_count=await count(Client),
            lots_total=await count(Lot),
            lots_available=await count(Lot, Lot.status == 'available'),
            lots_sold=await count(Lot, Lot.status == 'sold'),
            lots_reserved=await count(Lot, Lot.status == 'reserved'),
            users_count=await count(User, User.is_active.is_(True)),
            leads_count=await count(Lead),
            active_deals_count=active_deals,
            active_reservations_count=await count(Reservation, Reservation.status == 'active'),
            active_contracts_count=await count(Contract, Contract.status.in_(('draft', 'signed', 'active'))),
            total_received=Decimal(str(received)),
            total_pending=Decimal(str(pending)),
            deals_by_state=deals_by_state,
            pending_services_count=post_sale_stats['pending_services_count'],
            duat_in_progress_count=post_sale_stats['duat_in_progress_count'],
            documentation_issued_count=doc_counts.get('issued', 0) + doc_counts.get('reissued', 0),
            documentation_pending_count=doc_counts.get('draft', 0),
            post_sale_revenue=post_sale_stats['post_sale_revenue'],
        )
