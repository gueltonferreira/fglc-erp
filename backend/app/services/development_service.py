from uuid import UUID

from sqlalchemy import func, select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.real_estate import Development, Lot
from app.schemas.development import DevelopmentCreate, DevelopmentUpdate


class DevelopmentCreateForbiddenError(Exception):
    """Raised when a development is created outside the Zentra approval path."""

    def __init__(self, message: str = 'Criação directa de empreendimento não permitida'):
        self.message = message
        super().__init__(message)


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
    async def enable_system_create(db: AsyncSession) -> None:
        """Allow this transaction to insert developments without approval_request_id."""
        await db.execute(
            text("SELECT set_config('app.allow_system_development_create', 'on', true)")
        )

    @staticmethod
    async def create(
        db: AsyncSession,
        data: DevelopmentCreate,
        *,
        via_approval_request_id: UUID | None = None,
        created_by_id: UUID | None = None,
        allow_system: bool = False,
    ) -> Development:
        """Create a development.

        Production rule: customer installs must go through Zentra approval.
        Direct creates are limited to ``allow_system`` (seeds/migrations/tests)
        or an approved ``via_approval_request_id``.
        """
        if via_approval_request_id is None and not allow_system:
            raise DevelopmentCreateForbiddenError(
                'Empreendimentos só podem ser criados após aprovação Zentra (PLATFORM_ADMIN)'
            )

        if allow_system and via_approval_request_id is None:
            await DevelopmentService.enable_system_create(db)

        payload = data.model_dump()
        development = Development(**payload)
        if via_approval_request_id is not None:
            development.approval_request_id = via_approval_request_id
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
