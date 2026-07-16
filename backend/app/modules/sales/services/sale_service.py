from datetime import date
from decimal import Decimal
from uuid import UUID

from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.crm import Lead
from app.models.real_estate import Client, Contract, Development, Lot
from app.models.workflow import WorkflowInstance
from app.modules.sales.schemas.sale import (
    ContractResponse,
    ContractSummaryResponse,
    PaymentResponse,
    SaleDetailResponse,
    SaleListItem,
    SaleListResponse,
)
from app.modules.finance.services.calculator import FinanceCalculator
from app.modules.finance.services.receivable_service import ReceivableService
from app.modules.sales.services.finance_helper import SaleFinanceHelper
from app.modules.workflow.definitions.registry import WorkflowDefinitionRegistry
from app.modules.workflow.definitions.sale_lot import SALE_LOT_DEFINITION
from app.modules.workflow.domain.exceptions import WorkflowNotFoundError
from app.modules.reservations.schemas.reservation import ReservationResponse
from app.modules.reservations.services.reservation_service import ReservationService
from app.modules.workflow.services.sale_workflow_service import SaleWorkflowService


class SaleService:
    @staticmethod
    async def _load_deal_context(
        db: AsyncSession, instances: list[WorkflowInstance]
    ) -> tuple[dict[UUID, Client], dict[UUID, Lot], dict[UUID, Development], dict[UUID, Contract]]:
        client_ids = {i.client_id for i in instances if i.client_id}
        lot_ids = {i.lot_id for i in instances if i.lot_id}
        instance_ids = [i.id for i in instances]

        clients: dict[UUID, Client] = {}
        if client_ids:
            rows = (await db.execute(select(Client).where(Client.id.in_(client_ids)))).scalars().all()
            clients = {c.id: c for c in rows}

        lots: dict[UUID, Lot] = {}
        developments: dict[UUID, Development] = {}
        if lot_ids:
            rows = (await db.execute(select(Lot).where(Lot.id.in_(lot_ids)))).scalars().all()
            lots = {lot.id: lot for lot in rows}
            dev_ids = {lot.development_id for lot in rows}
            if dev_ids:
                dev_rows = (
                    await db.execute(select(Development).where(Development.id.in_(dev_ids)))
                ).scalars().all()
                developments = {d.id: d for d in dev_rows}

        contracts: dict[UUID, Contract] = {}
        if instance_ids:
            rows = (
                await db.execute(
                    select(Contract)
                    .options(selectinload(Contract.payments))
                    .where(
                        Contract.workflow_instance_id.in_(instance_ids),
                        Contract.deleted_at.is_(None),
                    )
                )
            ).scalars().all()
            contracts = {c.workflow_instance_id: c for c in rows if c.workflow_instance_id}

        return clients, lots, developments, contracts

    @staticmethod
    async def list_sales(
        db: AsyncSession,
        *,
        skip: int = 0,
        limit: int = 50,
        state: str | None = None,
        search: str | None = None,
        owner_id: UUID | None = None,
    ) -> SaleListResponse:
        from app.core.data_scope import workflow_owned_by

        query = (
            select(WorkflowInstance)
            .where(
                WorkflowInstance.deleted_at.is_(None),
                or_(
                    WorkflowInstance.workflow_type == SALE_LOT_DEFINITION.code,
                    WorkflowInstance.workflow_type == 'sale',
                ),
            )
            .order_by(WorkflowInstance.updated_at.desc())
        )
        if owner_id:
            query = query.where(workflow_owned_by(owner_id))
        if state:
            query = query.where(WorkflowInstance.current_state == state)

        if search:
            term = f'%{search.strip()}%'
            query = (
                query.outerjoin(Client, Client.id == WorkflowInstance.client_id)
                .outerjoin(Lot, Lot.id == WorkflowInstance.lot_id)
                .outerjoin(Lead, Lead.id == WorkflowInstance.lead_id)
                .where(
                    WorkflowInstance.reference_number.ilike(term)
                    | Client.full_name.ilike(term)
                    | Lot.lot_number.ilike(term)
                    | Lead.full_name.ilike(term)
                )
            )

        count_query = select(func.count()).select_from(query.subquery())
        total = (await db.execute(count_query)).scalar_one()
        result = await db.execute(query.offset(skip).limit(limit))
        instances = result.scalars().all()

        clients, lots, developments, contracts_by_wf = await SaleService._load_deal_context(
            db, instances
        )

        items: list[SaleListItem] = []
        definition = WorkflowDefinitionRegistry.get(SALE_LOT_DEFINITION.code)
        for instance in instances:
            client = clients.get(instance.client_id) if instance.client_id else None
            lot = lots.get(instance.lot_id) if instance.lot_id else None
            dev = developments.get(lot.development_id) if lot else None
            contract = contracts_by_wf.get(instance.id)

            items.append(
                SaleListItem(
                    id=instance.id,
                    reference_number=instance.reference_number,
                    current_state=instance.current_state,
                    current_state_label=definition.label_for(instance.current_state),
                    lead_id=instance.lead_id,
                    client_id=instance.client_id,
                    client_name=client.full_name if client else None,
                    lot_id=instance.lot_id,
                    lot_number=lot.lot_number if lot else None,
                    development_name=dev.name if dev else None,
                    contract_id=contract.id if contract else None,
                    contract_number=contract.contract_number if contract else None,
                    contract_status=contract.status if contract else None,
                    total_amount=contract.total_amount if contract else None,
                    total_paid=SaleFinanceHelper.total_paid(contract) if contract else None,
                    created_at=instance.created_at,
                    updated_at=instance.updated_at,
                )
            )

        return SaleListResponse(items=items, total=total, skip=skip, limit=limit)

    @staticmethod
    def _contract_to_response(contract: Contract) -> ContractResponse:
        payments = [
            PaymentResponse.model_validate(p)
            for p in sorted(contract.payments, key=lambda x: (x.installment_number or 0, x.due_date))
            if p.deleted_at is None
        ]
        return ContractResponse(
            id=contract.id,
            contract_number=contract.contract_number,
            sale_modality=contract.sale_modality,
            client_id=contract.client_id,
            lot_id=contract.lot_id,
            workflow_instance_id=contract.workflow_instance_id,
            contract_date=contract.contract_date,
            total_amount=contract.total_amount,
            down_payment=contract.down_payment,
            installment_count=contract.installment_count,
            status=contract.status,
            signed_at=contract.signed_at,
            payments=payments,
        )

    @staticmethod
    def _build_summary(contract: Contract) -> ContractSummaryResponse:
        active = [p for p in contract.payments if p.deleted_at is None and p.status != 'cancelled']
        total_paid = SaleFinanceHelper.total_paid(contract)
        total_due = sum(p.amount_due for p in active)
        outstanding = SaleFinanceHelper.total_outstanding(contract)
        return ContractSummaryResponse(
            total_amount=contract.total_amount,
            total_paid=total_paid,
            total_due=total_due,
            balance=max(outstanding, Decimal('0')),
            total_penalties=SaleFinanceHelper.total_penalties(contract),
            total_interest=FinanceCalculator.total_interest(contract),
            total_outstanding=outstanding,
            is_fully_paid=SaleFinanceHelper.is_fully_paid(contract),
            down_payment_paid=SaleFinanceHelper.is_down_payment_paid(contract),
            payments_count=len(active),
            paid_count=sum(1 for p in active if p.status == 'paid'),
            overdue_count=FinanceCalculator.overdue_count(contract),
        )

    @staticmethod
    async def get_sale_detail(db: AsyncSession, workflow_id: UUID) -> SaleDetailResponse:
        workflow = await SaleWorkflowService.get_by_id(db, workflow_id)
        reservation = await ReservationService.get_for_workflow(db, workflow_id)
        reservation_response = (
            await ReservationService._to_response(db, reservation) if reservation else None
        )
        contract = await SaleFinanceHelper.get_contract_by_workflow(db, workflow_id)
        contract_response = SaleService._contract_to_response(contract) if contract else None
        summary = SaleService._build_summary(contract) if contract else None
        if contract and summary:
            open_rcv = await ReceivableService.list_open_for_contract(db, contract.id)
            summary = summary.model_copy(update={'open_receivables_count': len(open_rcv)})
        return SaleDetailResponse(
            workflow=workflow,
            reservation=reservation_response,
            contract=contract_response,
            summary=summary,
        )

    @staticmethod
    async def get_workflow_instance(db: AsyncSession, workflow_id: UUID) -> WorkflowInstance:
        result = await db.execute(
            select(WorkflowInstance)
            .options(selectinload(WorkflowInstance.transitions))
            .where(
                WorkflowInstance.id == workflow_id,
                WorkflowInstance.deleted_at.is_(None),
            )
        )
        instance = result.scalar_one_or_none()
        if not instance:
            raise WorkflowNotFoundError('Venda não encontrada')
        return instance
