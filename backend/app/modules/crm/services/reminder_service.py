from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.crm import CommercialReminder
from app.modules.crm.schemas.reminder import ReminderCreate, ReminderResponse


class ReminderService:
    @staticmethod
    def _active(query):
        return query.where(CommercialReminder.deleted_at.is_(None), CommercialReminder.is_active.is_(True))

    @staticmethod
    def _to_response(reminder: CommercialReminder) -> ReminderResponse:
        return ReminderResponse(
            id=reminder.id,
            lead_id=reminder.lead_id,
            follow_up_id=reminder.follow_up_id,
            agenda_event_id=reminder.agenda_event_id,
            title=reminder.title,
            message=reminder.message,
            remind_at=reminder.remind_at,
            user_id=reminder.user_id,
            acknowledged_at=reminder.acknowledged_at,
            is_active=reminder.is_active,
            created_by_id=reminder.created_by_id,
            lead_name=reminder.lead.full_name if reminder.lead else None,
            created_at=reminder.created_at,
        )

    @staticmethod
    async def list(
        db: AsyncSession,
        *,
        skip: int = 0,
        limit: int = 50,
        user_id: UUID | None = None,
        pending_only: bool = False,
    ):
        query = (
            select(CommercialReminder)
            .options(selectinload(CommercialReminder.lead))
            .order_by(CommercialReminder.remind_at)
        )
        query = ReminderService._active(query)
        if user_id:
            query = query.where(CommercialReminder.user_id == user_id)
        if pending_only:
            query = query.where(CommercialReminder.acknowledged_at.is_(None))
        count_query = select(func.count()).select_from(query.subquery())
        total = (await db.execute(count_query)).scalar_one()
        result = await db.execute(query.offset(skip).limit(limit))
        items = [ReminderService._to_response(r) for r in result.scalars().all()]
        return items, total

    @staticmethod
    async def create(db: AsyncSession, data: ReminderCreate, created_by_id: UUID | None) -> CommercialReminder:
        reminder = CommercialReminder(**data.model_dump(), created_by_id=created_by_id)
        db.add(reminder)
        await db.flush()
        await db.refresh(reminder, attribute_names=['lead'])
        return reminder

    @staticmethod
    async def acknowledge(db: AsyncSession, reminder: CommercialReminder) -> CommercialReminder:
        reminder.acknowledged_at = datetime.now(UTC)
        await db.flush()
        await db.refresh(reminder, attribute_names=['lead'])
        return reminder

    @staticmethod
    async def get_by_id(db: AsyncSession, reminder_id: UUID) -> CommercialReminder | None:
        query = ReminderService._active(
            select(CommercialReminder)
            .options(selectinload(CommercialReminder.lead))
            .where(CommercialReminder.id == reminder_id)
        )
        result = await db.execute(query)
        return result.scalar_one_or_none()
