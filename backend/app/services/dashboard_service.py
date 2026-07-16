from decimal import Decimal
from uuid import UUID

from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.data_scope import owned_client_ids_query, workflow_owned_by
from app.models.crm import Lead
from app.models.real_estate import Client, Contract, Development, Lot, Payment, Reservation
from app.models.user import User
from app.models.workflow import WorkflowInstance
from app.modules.workflow.definitions.registry import WorkflowDefinitionRegistry
from app.modules.workflow.definitions.sale_lot import SALE_LOT_DEFINITION
from app.modules.workflow.definitions.sale_lot_states import SALE_LOT_TERMINAL_STATES
from app.models.post_sale import SaleDocumentationItem
from app.modules.post_sale.services.service_manager import PostSaleServiceManager
from app.schemas.dashboard import DashboardStatsResponse, DealStateCount


class DashboardService:
    @staticmethod
    async def get_stats(
        db: AsyncSession,
        *,
        owner_id: UUID | None = None,
    ) -> DashboardStatsResponse:
        """Return dashboard KPIs.

        When ``owner_id`` is set, aggregates are restricted to that commercial's portfolio.
        """
        scope = 'own' if owner_id else 'company'

        async def count(model, *filters):
            query = select(func.count()).select_from(model).where(model.deleted_at.is_(None), *filters)
            return (await db.execute(query)).scalar_one()

        deal_filters = [
            WorkflowInstance.deleted_at.is_(None),
            or_(
                WorkflowInstance.workflow_type == SALE_LOT_DEFINITION.code,
                WorkflowInstance.workflow_type == 'sale',
            ),
        ]
        if owner_id:
            deal_filters.append(workflow_owned_by(owner_id))

        deals_query = (
            select(WorkflowInstance.current_state, func.count())
            .where(*deal_filters)
            .group_by(WorkflowInstance.current_state)
        )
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

        payment_filters = [
            Payment.deleted_at.is_(None),
            Payment.status.in_(('paid', 'partial')),
            Contract.deleted_at.is_(None),
            Contract.status != 'cancelled',
        ]
        pending_filters = [
            Payment.deleted_at.is_(None),
            Payment.status.in_(('pending', 'partial', 'overdue')),
            Contract.deleted_at.is_(None),
            Contract.status != 'cancelled',
        ]
        if owner_id:
            payment_filters.extend(
                [
                    Payment.contract_id == Contract.id,
                    Contract.seller_id == owner_id,
                ]
            )
            pending_filters.extend(
                [
                    Payment.contract_id == Contract.id,
                    Contract.seller_id == owner_id,
                ]
            )
            received_q = (
                select(func.coalesce(func.sum(Payment.amount_paid), 0))
                .select_from(Payment)
                .join(Contract, Contract.id == Payment.contract_id)
                .where(*payment_filters)
            )
            pending_q = (
                select(func.coalesce(func.sum(Payment.amount_due - Payment.amount_paid), 0))
                .select_from(Payment)
                .join(Contract, Contract.id == Payment.contract_id)
                .where(*pending_filters)
            )
        else:
            received_q = (
                select(func.coalesce(func.sum(Payment.amount_paid), 0))
                .select_from(Payment)
                .join(Contract, Contract.id == Payment.contract_id)
                .where(*payment_filters)
            )
            pending_q = (
                select(func.coalesce(func.sum(Payment.amount_due - Payment.amount_paid), 0))
                .select_from(Payment)
                .join(Contract, Contract.id == Payment.contract_id)
                .where(*pending_filters)
            )

        received = (await db.execute(received_q)).scalar_one()
        pending = (await db.execute(pending_q)).scalar_one()

        if owner_id:
            owned_clients = owned_client_ids_query(owner_id).subquery()
            clients_count = (
                await db.execute(
                    select(func.count())
                    .select_from(Client)
                    .where(
                        Client.deleted_at.is_(None),
                        Client.id.in_(select(owned_clients.c.client_id)),
                    )
                )
            ).scalar_one()
            leads_count = await count(Lead, Lead.owner_id == owner_id)
            active_reservations_count = await count(
                Reservation,
                Reservation.status == 'active',
                Reservation.seller_id == owner_id,
            )
            active_contracts_count = await count(
                Contract,
                Contract.status.in_(('draft', 'signed', 'active')),
                Contract.seller_id == owner_id,
            )
            post_sale_stats = await PostSaleServiceManager.dashboard_counts(db, owner_id=owner_id)
            doc_filters = [
                SaleDocumentationItem.deleted_at.is_(None),
                SaleDocumentationItem.workflow_instance_id == WorkflowInstance.id,
                workflow_owned_by(owner_id),
            ]
            doc_rows = (
                await db.execute(
                    select(SaleDocumentationItem.status, func.count())
                    .select_from(SaleDocumentationItem)
                    .join(
                        WorkflowInstance,
                        WorkflowInstance.id == SaleDocumentationItem.workflow_instance_id,
                    )
                    .where(*doc_filters)
                    .group_by(SaleDocumentationItem.status)
                )
            ).all()
            # Lot inventory remains operational catalog for sellers; users_count is company-only.
            users_count = 0
        else:
            clients_count = await count(Client)
            leads_count = await count(Lead)
            active_reservations_count = await count(Reservation, Reservation.status == 'active')
            active_contracts_count = await count(
                Contract, Contract.status.in_(('draft', 'signed', 'active'))
            )
            post_sale_stats = await PostSaleServiceManager.dashboard_counts(db)
            doc_rows = (
                await db.execute(
                    select(SaleDocumentationItem.status, func.count()).where(
                        SaleDocumentationItem.deleted_at.is_(None)
                    ).group_by(SaleDocumentationItem.status)
                )
            ).all()
            users_count = await count(User, User.is_active.is_(True))

        doc_counts = {status: count for status, count in doc_rows}

        return DashboardStatsResponse(
            scope=scope,
            developments_count=await count(Development),
            clients_count=clients_count,
            lots_total=await count(Lot),
            lots_available=await count(Lot, Lot.status == 'available'),
            lots_sold=await count(Lot, Lot.status == 'sold'),
            lots_reserved=await count(Lot, Lot.status == 'reserved'),
            lots_in_payment=await count(Lot, Lot.status == 'in_payment'),
            users_count=users_count,
            leads_count=leads_count,
            active_deals_count=active_deals,
            active_reservations_count=active_reservations_count,
            active_contracts_count=active_contracts_count,
            total_received=Decimal(str(received)),
            total_pending=Decimal(str(pending)),
            deals_by_state=deals_by_state,
            pending_services_count=post_sale_stats['pending_services_count'],
            duat_in_progress_count=post_sale_stats['duat_in_progress_count'],
            documentation_issued_count=doc_counts.get('issued', 0) + doc_counts.get('reissued', 0),
            documentation_pending_count=doc_counts.get('draft', 0),
            post_sale_revenue=post_sale_stats['post_sale_revenue'],
        )
