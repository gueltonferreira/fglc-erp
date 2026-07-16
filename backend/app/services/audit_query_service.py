from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import joinedload

from app.models.real_estate import AuditLog


class AuditQueryService:
    @staticmethod
    async def list(
        db: AsyncSession,
        *,
        skip: int = 0,
        limit: int = 50,
        entity_name: str | None = None,
        entity_id: UUID | None = None,
        action: str | None = None,
    ) -> tuple[list[AuditLog], int]:
        query = (
            select(AuditLog)
            .options(joinedload(AuditLog.user))
            .order_by(AuditLog.created_at.desc())
        )
        if entity_name:
            query = query.where(AuditLog.entity_name == entity_name)
        if entity_id:
            query = query.where(AuditLog.entity_id == entity_id)
        if action:
            query = query.where(AuditLog.action == action)
        count_query = select(func.count()).select_from(query.subquery())
        total = (await db.execute(count_query)).scalar_one()
        result = await db.execute(query.offset(skip).limit(limit))
        return list(result.scalars().all()), total
