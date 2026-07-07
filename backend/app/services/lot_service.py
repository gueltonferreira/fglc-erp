from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.real_estate import Lot
from app.schemas.lot import LotCreate, LotUpdate
from app.services.development_service import DevelopmentService


class LotService:
    @staticmethod
    def _active(query):
        return query.where(Lot.deleted_at.is_(None))

    @staticmethod
    async def list(
        db: AsyncSession,
        *,
        skip: int = 0,
        limit: int = 50,
        search: str | None = None,
        development_id: UUID | None = None,
        status: str | None = None,
    ):
        query = (
            select(Lot)
            .options(selectinload(Lot.development))
            .order_by(Lot.lot_number)
        )
        query = LotService._active(query)
        if development_id:
            query = query.where(Lot.development_id == development_id)
        if status:
            query = query.where(Lot.status == status)
        if search:
            term = f'%{search.strip()}%'
            query = query.where(
                Lot.lot_number.ilike(term)
                | Lot.block.ilike(term)
                | Lot.registry_number.ilike(term)
            )
        count_query = select(func.count()).select_from(query.subquery())
        total = (await db.execute(count_query)).scalar_one()
        result = await db.execute(query.offset(skip).limit(limit))
        return result.scalars().all(), total

    @staticmethod
    async def get_by_id(db: AsyncSession, lot_id: UUID) -> Lot | None:
        query = LotService._active(
            select(Lot)
            .options(selectinload(Lot.development))
            .where(Lot.id == lot_id)
        )
        result = await db.execute(query)
        return result.scalar_one_or_none()

    @staticmethod
    async def create(db: AsyncSession, data: LotCreate) -> Lot:
        development = await DevelopmentService.get_by_id(db, data.development_id)
        if not development:
            raise ValueError('Development not found')
        lot = Lot(**data.model_dump())
        db.add(lot)
        await db.flush()
        await db.refresh(lot, attribute_names=['development'])
        return lot

    @staticmethod
    async def update(db: AsyncSession, lot: Lot, data: LotUpdate) -> Lot:
        for field, value in data.model_dump(exclude_unset=True).items():
            setattr(lot, field, value)
        await db.flush()
        await db.refresh(lot, attribute_names=['development'])
        return lot

    @staticmethod
    async def soft_delete(db: AsyncSession, lot: Lot) -> None:
        lot.soft_delete()
        await db.flush()

    @staticmethod
    async def count_by_status(db: AsyncSession, status: str) -> int:
        query = select(func.count()).select_from(Lot).where(
            Lot.status == status,
            Lot.deleted_at.is_(None),
        )
        return (await db.execute(query)).scalar_one()
