from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.crm import CommercialAgendaEvent, CommercialReminder
from app.modules.crm.schemas.agenda import AgendaEventCreate, AgendaEventResponse, AgendaEventUpdate


class AgendaService:
    @staticmethod
    def _active(query):
        return query.where(CommercialAgendaEvent.deleted_at.is_(None))

    @staticmethod
    def _to_response(event: CommercialAgendaEvent) -> AgendaEventResponse:
        return AgendaEventResponse(
            id=event.id,
            lead_id=event.lead_id,
            title=event.title,
            description=event.description,
            event_type=event.event_type,
            scheduled_at=event.scheduled_at,
            duration_minutes=event.duration_minutes,
            location=event.location,
            status=event.status,
            assigned_to_id=event.assigned_to_id,
            created_by_id=event.created_by_id,
            assigned_to_name=event.assigned_to.full_name if event.assigned_to else None,
            lead_name=event.lead.full_name if event.lead else None,
            created_at=event.created_at,
        )

    @staticmethod
    async def list(
        db: AsyncSession,
        *,
        skip: int = 0,
        limit: int = 100,
        lead_id: UUID | None = None,
        assigned_to_id: UUID | None = None,
        status: str | None = None,
    ):
        query = (
            select(CommercialAgendaEvent)
            .options(
                selectinload(CommercialAgendaEvent.assigned_to),
                selectinload(CommercialAgendaEvent.lead),
            )
            .order_by(CommercialAgendaEvent.scheduled_at)
        )
        query = AgendaService._active(query)
        if lead_id:
            query = query.where(CommercialAgendaEvent.lead_id == lead_id)
        if assigned_to_id:
            query = query.where(CommercialAgendaEvent.assigned_to_id == assigned_to_id)
        if status:
            query = query.where(CommercialAgendaEvent.status == status)
        count_query = select(func.count()).select_from(query.subquery())
        total = (await db.execute(count_query)).scalar_one()
        result = await db.execute(query.offset(skip).limit(limit))
        items = [AgendaService._to_response(e) for e in result.scalars().all()]
        return items, total

    @staticmethod
    async def create(
        db: AsyncSession,
        data: AgendaEventCreate,
        created_by_id: UUID | None,
    ) -> CommercialAgendaEvent:
        event = CommercialAgendaEvent(
            **data.model_dump(exclude={'assigned_to_id'}),
            created_by_id=created_by_id,
            assigned_to_id=data.assigned_to_id or created_by_id,
        )
        db.add(event)
        await db.flush()

        if event.assigned_to_id:
            reminder = CommercialReminder(
                lead_id=data.lead_id,
                agenda_event_id=event.id,
                title=f'Agenda: {data.title}',
                message=data.description,
                remind_at=data.scheduled_at,
                user_id=event.assigned_to_id,
                created_by_id=created_by_id,
            )
            db.add(reminder)
            await db.flush()

        await db.refresh(event, attribute_names=['assigned_to', 'lead'])
        return event

    @staticmethod
    async def update(
        db: AsyncSession,
        event: CommercialAgendaEvent,
        data: AgendaEventUpdate,
    ) -> CommercialAgendaEvent:
        for field, value in data.model_dump(exclude_unset=True).items():
            setattr(event, field, value)
        await db.flush()
        await db.refresh(event, attribute_names=['assigned_to', 'lead'])
        return event

    @staticmethod
    async def get_by_id(db: AsyncSession, event_id: UUID) -> CommercialAgendaEvent | None:
        query = AgendaService._active(
            select(CommercialAgendaEvent)
            .options(
                selectinload(CommercialAgendaEvent.assigned_to),
                selectinload(CommercialAgendaEvent.lead),
            )
            .where(CommercialAgendaEvent.id == event_id)
        )
        result = await db.execute(query)
        return result.scalar_one_or_none()
