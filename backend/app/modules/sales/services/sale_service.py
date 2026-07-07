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
from app.modules.sales.services.finance_helper import SaleFinanceHelper
from app.modules.workflow.definitions.registry import WorkflowDefinitionRegistry
from app.modules.workflow.definitions.sale_lot import SALE_LOT_DEFINITION
from app.modules.workflow.domain.exceptions import WorkflowNotFoundError
from app.modules.workflow.services.sale_workflow_service import SaleWorkflowService


class SaleService:
    @staticmethod
    async def list_sales(
        db: AsyncSession,
        *,
        skip: int = 0,
        limit: int = 50,
        state: str | None = None,
        search: str | None = None,
    ) -> SaleListResponse:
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

        items: list[SaleListItem] = []
        definition = WorkflowDefinitionRegistry.get(SALE_LOT_DEFINITION.code)
        for instance in instances:
            client_name = None
            lot_number = None
            development_name = None
            contract_number = None
            contract_status = None
            total_amount = None
            total_paid = None

            if instance.client_id:
                client = await db.get(Client, instance.client_id)
                client_name = client.full_name if client else None
            if instance.lot_id:
                lot = await db.get(Lot, instance.lot_id)
                if lot:
                    lot_number = lot.lot_number
                    dev = await db.get(Development, lot.development_id)
                    development_name = dev.name if dev else None

            contract = await SaleFinanceHelper.get_contract_by_workflow(db, instance.id)
            if contract:
                contract_number = contract.contract_number
                contract_status = contract.status
                total_amount = contract.total_amount
                total_paid = SaleFinanceHelper.total_paid(contract)

            items.append(
                SaleListItem(
                    id=instance.id,
                    reference_number=instance.reference_number,
                    current_state=instance.current_state,
                    current_state_label=definition.label_for(instance.current_state),
                    lead_id=instance.lead_id,
                    client_id=instance.client_id,
                    client_name=client_name,
                    lot_id=instance.lot_id,
                    lot_number=lot_number,
                    development_name=development_name,
                    contract_id=contract.id if contract else None,
                    contract_number=contract_number,
                    contract_status=contract_status,
                    total_amount=total_amount,
                    total_paid=total_paid,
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
        return ContractSummaryResponse(
            total_amount=contract.total_amount,
            total_paid=total_paid,
            total_due=total_due,
            balance=max(contract.total_amount - total_paid, 0),
            is_fully_paid=SaleFinanceHelper.is_fully_paid(contract),
            down_payment_paid=SaleFinanceHelper.is_down_payment_paid(contract),
            payments_count=len(active),
            paid_count=sum(1 for p in active if p.status == 'paid'),
        )

    @staticmethod
    async def get_sale_detail(db: AsyncSession, workflow_id: UUID) -> SaleDetailResponse:
        workflow = await SaleWorkflowService.get_by_id(db, workflow_id)
        contract = await SaleFinanceHelper.get_contract_by_workflow(db, workflow_id)
        contract_response = SaleService._contract_to_response(contract) if contract else None
        summary = SaleService._build_summary(contract) if contract else None
        return SaleDetailResponse(
            workflow=workflow.model_dump(),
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
