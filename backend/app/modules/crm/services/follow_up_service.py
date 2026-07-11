from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.crm import CommercialFollowUp, CommercialReminder, Lead
from app.modules.crm.constants import FollowUpStatus
from app.modules.crm.schemas.follow_up import FollowUpCreate, FollowUpResponse, FollowUpUpdate


class FollowUpService:
    @staticmethod
    def _active(query):
        return query.where(CommercialFollowUp.deleted_at.is_(None))

    @staticmethod
    def _to_response(follow_up: CommercialFollowUp, lead_name: str | None = None) -> FollowUpResponse:
        return FollowUpResponse(
            id=follow_up.id,
            lead_id=follow_up.lead_id,
            title=follow_up.title,
            description=follow_up.description,
            due_at=follow_up.due_at,
            status=follow_up.status,
            completed_at=follow_up.completed_at,
            assigned_to_id=follow_up.assigned_to_id,
            created_by_id=follow_up.created_by_id,
            assigned_to_name=follow_up.assigned_to.full_name if follow_up.assigned_to else None,
            lead_name=lead_name,
            created_at=follow_up.created_at,
        )

    @staticmethod
    async def list(
        db: AsyncSession,
        *,
        skip: int = 0,
        limit: int = 50,
        lead_id: UUID | None = None,
        status: str | None = None,
        assigned_to_id: UUID | None = None,
    ):
        query = (
            select(CommercialFollowUp)
            .options(selectinload(CommercialFollowUp.assigned_to), selectinload(CommercialFollowUp.lead))
            .order_by(CommercialFollowUp.due_at)
        )
        query = FollowUpService._active(query)
        if lead_id:
            query = query.where(CommercialFollowUp.lead_id == lead_id)
        if status:
            query = query.where(CommercialFollowUp.status == status)
        if assigned_to_id:
            query = query.where(CommercialFollowUp.assigned_to_id == assigned_to_id)
        count_query = select(func.count()).select_from(query.subquery())
        total = (await db.execute(count_query)).scalar_one()
        result = await db.execute(query.offset(skip).limit(limit))
        items = [
            FollowUpService._to_response(fu, fu.lead.full_name if fu.lead else None)
            for fu in result.scalars().all()
        ]
        return items, total

    @staticmethod
    async def create(
        db: AsyncSession,
        data: FollowUpCreate,
        created_by_id: UUID | None,
    ) -> CommercialFollowUp:
        lead = await db.get(Lead, data.lead_id)
        if not lead or lead.deleted_at is not None:
            raise ValueError('Lead não encontrado')
        follow_up = CommercialFollowUp(
            **data.model_dump(exclude={'assigned_to_id'}),
            created_by_id=created_by_id,
            assigned_to_id=data.assigned_to_id or created_by_id,
        )
        db.add(follow_up)
        await db.flush()

        reminder_user_id = follow_up.assigned_to_id or created_by_id
        if reminder_user_id:
            reminder = CommercialReminder(
                lead_id=data.lead_id,
                follow_up_id=follow_up.id,
                title=f'Follow-up: {data.title}',
                message=data.description,
                remind_at=data.due_at,
                user_id=reminder_user_id,
                created_by_id=created_by_id,
            )
            db.add(reminder)
            await db.flush()
        await db.refresh(follow_up, attribute_names=['assigned_to', 'lead'])
        return follow_up

    @staticmethod
    async def update(db: AsyncSession, follow_up: CommercialFollowUp, data: FollowUpUpdate) -> CommercialFollowUp:
        updates = data.model_dump(exclude_unset=True)
        if updates.get('status') == FollowUpStatus.COMPLETED:
            follow_up.completed_at = datetime.now(UTC)
        for field, value in updates.items():
            setattr(follow_up, field, value)
        await db.flush()
        await db.refresh(follow_up, attribute_names=['assigned_to', 'lead'])
        return follow_up

    @staticmethod
    async def get_by_id(db: AsyncSession, follow_up_id: UUID) -> CommercialFollowUp | None:
        query = FollowUpService._active(
            select(CommercialFollowUp)
            .options(selectinload(CommercialFollowUp.assigned_to), selectinload(CommercialFollowUp.lead))
            .where(CommercialFollowUp.id == follow_up_id)
        )
        result = await db.execute(query)
        return result.scalar_one_or_none()
