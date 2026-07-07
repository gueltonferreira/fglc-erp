from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.security import get_password_hash, verify_password
from app.models.user import User
from app.schemas.user import UserCreate, UserUpdate


class UserService:
    @staticmethod
    def _active(query):
        return query.where(User.deleted_at.is_(None))

    @staticmethod
    async def get_by_email(db: AsyncSession, email: str) -> User | None:
        query = UserService._active(select(User).where(User.email == email.lower()))
        result = await db.execute(query)
        return result.scalar_one_or_none()

    @staticmethod
    async def get_by_id(db: AsyncSession, user_id: UUID) -> User | None:
        query = UserService._active(
            select(User).options(selectinload(User.role)).where(User.id == user_id)
        )
        result = await db.execute(query)
        return result.scalar_one_or_none()

    @staticmethod
    async def list(db: AsyncSession, *, skip: int = 0, limit: int = 50, search: str | None = None):
        query = select(User).options(selectinload(User.role)).order_by(User.full_name)
        query = UserService._active(query)
        if search:
            term = f'%{search.strip()}%'
            query = query.where(User.full_name.ilike(term) | User.email.ilike(term))
        count_query = select(func.count()).select_from(query.subquery())
        total = (await db.execute(count_query)).scalar_one()
        result = await db.execute(query.offset(skip).limit(limit))
        return result.scalars().all(), total

    @staticmethod
    async def create(
        db: AsyncSession,
        user_in: UserCreate,
        is_superuser: bool = False,
        role_id=None,
    ) -> User:
        user = User(
            email=user_in.email.lower(),
            full_name=user_in.full_name,
            hashed_password=get_password_hash(user_in.password),
            is_superuser=is_superuser,
            role_id=role_id or user_in.role_id,
        )
        db.add(user)
        await db.flush()
        await db.refresh(user, attribute_names=['role'])
        return user

    @staticmethod
    async def update(db: AsyncSession, user: User, data: UserUpdate, password: str | None = None) -> User:
        updates = data.model_dump(exclude_unset=True)
        for field, value in updates.items():
            setattr(user, field, value)
        if password:
            user.hashed_password = get_password_hash(password)
        await db.flush()
        await db.refresh(user, attribute_names=['role'])
        return user

    @staticmethod
    async def soft_delete(db: AsyncSession, user: User) -> None:
        user.soft_delete()
        user.is_active = False
        await db.flush()

    @staticmethod
    async def authenticate(db: AsyncSession, email: str, password: str) -> User | None:
        user = await UserService.get_by_email(db, email.lower())
        if not user or not verify_password(password, user.hashed_password):
            return None
        if not user.is_active:
            return None
        return user
