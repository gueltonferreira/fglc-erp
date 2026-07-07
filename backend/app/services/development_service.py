from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.real_estate import Development, Lot
from app.schemas.development import DevelopmentCreate, DevelopmentUpdate


class DevelopmentService:
    @staticmethod
    def _active(query):
        return query.where(Development.deleted_at.is_(None))

    @staticmethod
    async def list(db: AsyncSession, *, skip: int = 0, limit: int = 50, search: str | None = None):
        query = select(Development).order_by(Development.name)
        query = DevelopmentService._active(query)
        if search:
            term = f'%{search.strip()}%'
            query = query.where(
                Development.name.ilike(term) | Development.code.ilike(term)
            )
        count_query = select(func.count()).select_from(query.subquery())
        total = (await db.execute(count_query)).scalar_one()
        result = await db.execute(query.offset(skip).limit(limit))
        return result.scalars().all(), total

    @staticmethod
    async def get_by_id(db: AsyncSession, development_id: UUID) -> Development | None:
        query = DevelopmentService._active(
            select(Development).where(Development.id == development_id)
        )
        result = await db.execute(query)
        return result.scalar_one_or_none()

    @staticmethod
    async def get_by_code(db: AsyncSession, code: str) -> Development | None:
        query = DevelopmentService._active(
            select(Development).where(Development.code == code)
        )
        result = await db.execute(query)
        return result.scalar_one_or_none()

    @staticmethod
    async def create(db: AsyncSession, data: DevelopmentCreate) -> Development:
        development = Development(**data.model_dump())
        db.add(development)
        await db.flush()
        await db.refresh(development)
        return development

    @staticmethod
    async def update(db: AsyncSession, development: Development, data: DevelopmentUpdate) -> Development:
        for field, value in data.model_dump(exclude_unset=True).items():
            setattr(development, field, value)
        await db.flush()
        await db.refresh(development)
        return development

    @staticmethod
    async def soft_delete(db: AsyncSession, development: Development) -> None:
        development.soft_delete()
        await db.flush()

    @staticmethod
    async def count_lots(db: AsyncSession, development_id: UUID) -> int:
        query = select(func.count()).select_from(Lot).where(
            Lot.development_id == development_id,
            Lot.deleted_at.is_(None),
        )
        return (await db.execute(query)).scalar_one()
