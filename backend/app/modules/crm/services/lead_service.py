from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.audit_service import AuditService
from app.models.crm import Lead
from app.models.real_estate import Client, Development
from app.modules.crm.constants import LEAD_PIPELINE_ORDER, LEAD_STATUS_LABELS, LeadStatus
from app.modules.crm.schemas.lead import LeadCreate, LeadResponse, LeadUpdate, PipelineColumn
from app.modules.workflow.domain.exceptions import (
    InvalidTransitionError,
    WorkflowRuleViolationError,
)
from app.schemas.client import ClientCreate
from app.modules.workflow.services.sale_workflow_service import SaleWorkflowService


class LeadService:
    @staticmethod
    def _active(query):
        return query.where(Lead.deleted_at.is_(None))

    @staticmethod
    async def _next_lead_number(db: AsyncSession) -> str:
        from app.core.sequence import allocate_next_code

        return await allocate_next_code(
            db,
            table='leads',
            column='lead_number',
            regex=r'^LEAD-([0-9]+)$',
            format_spec='LEAD-{n:04d}',
            lock_key=41002,
        )

    @staticmethod
    async def _next_client_number(db: AsyncSession) -> str:
        from app.services.client_service import ClientService

        return await ClientService._next_client_number(db)

    @staticmethod
    def _to_response(lead: Lead, development_name: str | None = None, owner_name: str | None = None, client_number: str | None = None) -> LeadResponse:
        return LeadResponse(
            id=lead.id,
            lead_number=lead.lead_number,
            full_name=lead.full_name,
            email=lead.email,
            phone=lead.phone,
            origin=lead.origin,
            interest=lead.interest,
            budget=lead.budget,
            status=lead.status,
            development_id=lead.development_id,
            owner_id=lead.owner_id,
            client_id=lead.client_id,
            notes=lead.notes,
            lost_reason=lead.lost_reason,
            converted_at=lead.converted_at,
            created_at=lead.created_at,
            updated_at=lead.updated_at,
            development_name=development_name,
            owner_name=owner_name,
            client_number=client_number,
        )

    @staticmethod
    async def _enrich_lead(db: AsyncSession, lead: Lead) -> LeadResponse:
        development_name = None
        if lead.development_id:
            dev = await db.get(Development, lead.development_id)
            development_name = dev.name if dev else None
        owner_name = lead.owner.full_name if lead.owner else None
        client_number = None
        if lead.client_id:
            client = await db.get(Client, lead.client_id)
            client_number = client.client_number if client else None
        return LeadService._to_response(lead, development_name, owner_name, client_number)

    @staticmethod
    async def list(
        db: AsyncSession,
        *,
        skip: int = 0,
        limit: int = 50,
        search: str | None = None,
        status: str | None = None,
        owner_id: UUID | None = None,
    ):
        query = (
            select(Lead)
            .options(selectinload(Lead.owner))
            .order_by(Lead.created_at.desc())
        )
        query = LeadService._active(query)
        if search:
            term = f'%{search.strip()}%'
            query = query.where(
                Lead.full_name.ilike(term)
                | Lead.lead_number.ilike(term)
                | Lead.email.ilike(term)
                | Lead.phone.ilike(term)
            )
        if status:
            query = query.where(Lead.status == status)
        if owner_id:
            query = query.where(Lead.owner_id == owner_id)
        count_query = select(func.count()).select_from(query.subquery())
        total = (await db.execute(count_query)).scalar_one()
        result = await db.execute(query.offset(skip).limit(limit))
        leads = result.scalars().all()
        items = [await LeadService._enrich_lead(db, lead) for lead in leads]
        return items, total

    @staticmethod
    async def get_pipeline(db: AsyncSession, owner_id: UUID | None = None):
        query = (
            select(Lead)
            .options(selectinload(Lead.owner))
            .order_by(Lead.updated_at.desc())
        )
        query = LeadService._active(query)
        if owner_id:
            query = query.where(Lead.owner_id == owner_id)
        result = await db.execute(query)
        all_leads = result.scalars().all()
        enriched = [await LeadService._enrich_lead(db, lead) for lead in all_leads]
        by_status: dict[str, list[LeadResponse]] = {s: [] for s in LEAD_PIPELINE_ORDER}
        for lead in enriched:
            if lead.status in by_status:
                by_status[lead.status].append(lead)
        columns = [
            PipelineColumn(
                status=status,
                label=LEAD_STATUS_LABELS.get(status, status),
                leads=by_status.get(status, []),
            )
            for status in LEAD_PIPELINE_ORDER
        ]
        return columns, len(enriched)

    @staticmethod
    async def get_by_id(db: AsyncSession, lead_id: UUID) -> Lead | None:
        query = LeadService._active(
            select(Lead).options(selectinload(Lead.owner)).where(Lead.id == lead_id)
        )
        result = await db.execute(query)
        return result.scalar_one_or_none()

    @staticmethod
    async def create(
        db: AsyncSession,
        data: LeadCreate,
        owner_id: UUID | None = None,
        *,
        user_id: UUID | None = None,
    ) -> Lead:
        payload = data.model_dump()
        if payload.get('email'):
            payload['email'] = str(payload['email']).lower()
        if not payload.get('owner_id') and owner_id:
            payload['owner_id'] = owner_id
        client_id = payload.get('client_id')
        if client_id:
            from app.models.real_estate import Client

            client = await db.get(Client, client_id)
            if not client or client.deleted_at is not None:
                raise ValueError('Cliente não encontrado')
            if not payload.get('full_name'):
                payload['full_name'] = client.full_name
            if not payload.get('email') and client.email:
                payload['email'] = client.email
            if not payload.get('phone') and client.phone:
                payload['phone'] = client.phone
        lead = Lead(lead_number=await LeadService._next_lead_number(db), **payload)
        db.add(lead)
        await db.flush()
        await db.refresh(lead, attribute_names=['owner'])
        await SaleWorkflowService.ensure_for_lead(db, lead, owner_id)
        await AuditService.log(
            db,
            user_id=user_id or owner_id,
            action='lead.create',
            entity_name='lead',
            entity_id=lead.id,
            new_values={'lead_number': lead.lead_number, 'full_name': lead.full_name, 'status': lead.status},
        )
        return lead

    @staticmethod
    async def update(
        db: AsyncSession,
        lead: Lead,
        data: LeadUpdate,
        *,
        user_id: UUID | None = None,
    ) -> Lead:
        old_status = lead.status
        updates = data.model_dump(exclude_unset=True)
        if 'email' in updates and updates['email'] is not None:
            updates['email'] = str(updates['email']).lower()
        new_status = updates.get('status')
        if new_status == LeadStatus.CONVERTED and lead.status != LeadStatus.CONVERTED:
            return await LeadService.convert_to_client(db, lead, user_id=user_id)
        if new_status:
            from app.modules.workflow.integrations.sale_lot import LEAD_STATUS_TO_WORKFLOW

            if new_status in LEAD_STATUS_TO_WORKFLOW:
                try:
                    await SaleWorkflowService.sync_from_lead_status(db, lead, new_status, None)
                except (InvalidTransitionError, WorkflowRuleViolationError) as exc:
                    raise ValueError(str(exc)) from exc
            else:
                lead.status = new_status
        for field, value in updates.items():
            if field == 'status':
                continue
            setattr(lead, field, value)
        await db.flush()
        await db.refresh(lead, attribute_names=['owner'])
        await AuditService.log(
            db,
            user_id=user_id,
            action='lead.update',
            entity_name='lead',
            entity_id=lead.id,
            old_values={'status': old_status},
            new_values={'status': lead.status, 'updates': list(updates.keys())},
        )
        return lead

    @staticmethod
    async def update_status(
        db: AsyncSession,
        lead: Lead,
        status: str,
        lost_reason: str | None = None,
        user_id: UUID | None = None,
    ) -> Lead:
        if status == LeadStatus.CONVERTED:
            return await LeadService.convert_to_client(db, lead, user_id=user_id)

        from app.modules.workflow.integrations.sale_lot import LEAD_STATUS_TO_WORKFLOW

        if status in LEAD_STATUS_TO_WORKFLOW:
            try:
                await SaleWorkflowService.sync_from_lead_status(
                    db, lead, status, user_id, lost_reason=lost_reason
                )
            except (InvalidTransitionError, WorkflowRuleViolationError) as exc:
                raise ValueError(str(exc)) from exc
        else:
            lead.status = status
            if status == LeadStatus.LOST and lost_reason:
                lead.lost_reason = lost_reason
        await db.flush()
        await db.refresh(lead, attribute_names=['owner'])
        return lead

    @staticmethod
    async def convert_to_client(
        db: AsyncSession,
        lead: Lead,
        *,
        user_id: UUID | None = None,
    ) -> Lead:
        if lead.client_id:
            lead.status = LeadStatus.CONVERTED
            if not lead.converted_at:
                lead.converted_at = datetime.now(UTC)
            await db.flush()
            await db.refresh(lead, attribute_names=['owner'])
            return lead

        client_number = await LeadService._next_client_number(db)
        client_data = ClientCreate(
            client_number=client_number,
            full_name=lead.full_name,
            email=lead.email,
            phone=lead.phone,
            notes=lead.notes or f'Convertido do lead {lead.lead_number}',
            is_active=True,
        )
        payload = client_data.model_dump()
        if payload.get('email'):
            payload['email'] = str(payload['email']).lower()
        client = Client(**payload)
        db.add(client)
        await db.flush()

        lead.client_id = client.id
        lead.status = LeadStatus.CONVERTED
        lead.converted_at = datetime.now(UTC)
        await db.flush()
        await SaleWorkflowService.link_client_on_convert(db, lead)
        await AuditService.log(
            db,
            user_id=user_id,
            action='lead.convert',
            entity_name='lead',
            entity_id=lead.id,
            new_values={'client_id': str(lead.client_id), 'client_number': client_number},
        )
        await db.refresh(lead, attribute_names=['owner'])
        return lead

    @staticmethod
    async def soft_delete(
        db: AsyncSession,
        lead: Lead,
        *,
        user_id: UUID | None = None,
    ) -> None:
        if lead.status == LeadStatus.CONVERTED:
            raise ValueError('Não é possível eliminar lead convertido')
        lead.soft_delete()
        await AuditService.log(
            db,
            user_id=user_id,
            action='lead.delete',
            entity_name='lead',
            entity_id=lead.id,
            old_values={'lead_number': lead.lead_number, 'status': lead.status},
        )
        await db.flush()
