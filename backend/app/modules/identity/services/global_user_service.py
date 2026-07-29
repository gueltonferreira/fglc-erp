"""GlobalUser service — identity CRUD, lockout, status management (Phase 2.3)."""

from __future__ import annotations

import datetime
from uuid import UUID

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import get_password_hash, verify_password
from app.models.global_user import GlobalUser
from app.models.tenant_management_enums import UserStatus

MAX_FAILED_ATTEMPTS = 5
LOCKOUT_MINUTES = 30


class GlobalUserService:

    @staticmethod
    def _normalize_email(email: str) -> str:
        return email.strip().lower()

    @classmethod
    async def create(
        cls,
        db: AsyncSession,
        *,
        email: str,
        password: str,
        full_name: str,
        phone: str | None = None,
    ) -> GlobalUser:
        normalized = cls._normalize_email(email)
        user = GlobalUser(
            email=normalized,
            hashed_password=get_password_hash(password),
            full_name=full_name,
            phone=phone,
            status=UserStatus.ACTIVE,
        )
        db.add(user)
        await db.flush()
        return user

    @classmethod
    async def get_by_id(cls, db: AsyncSession, user_id: UUID) -> GlobalUser | None:
        result = await db.execute(
            select(GlobalUser).where(GlobalUser.id == user_id, GlobalUser.deleted_at.is_(None))
        )
        return result.scalar_one_or_none()

    @classmethod
    async def get_by_email(cls, db: AsyncSession, email: str) -> GlobalUser | None:
        normalized = cls._normalize_email(email)
        result = await db.execute(
            select(GlobalUser).where(GlobalUser.email == normalized, GlobalUser.deleted_at.is_(None))
        )
        return result.scalar_one_or_none()

    @classmethod
    async def authenticate(cls, db: AsyncSession, email: str, password: str) -> GlobalUser | None:
        user = await cls.get_by_email(db, email)
        if user is None:
            return None
        if user.status != UserStatus.ACTIVE:
            return None
        if cls.is_locked(user):
            return None
        if not verify_password(password, user.hashed_password):
            await cls.record_failed_login(db, user)
            return None
        await cls.record_successful_login(db, user)
        return user

    @staticmethod
    def is_locked(user: GlobalUser) -> bool:
        if user.locked_until is None:
            return False
        return datetime.datetime.now(datetime.UTC) < user.locked_until

    @classmethod
    async def record_failed_login(cls, db: AsyncSession, user: GlobalUser) -> None:
        user.failed_login_attempts += 1
        if user.failed_login_attempts >= MAX_FAILED_ATTEMPTS:
            user.locked_until = datetime.datetime.now(datetime.UTC) + datetime.timedelta(minutes=LOCKOUT_MINUTES)
        await db.flush()

    @classmethod
    async def record_successful_login(cls, db: AsyncSession, user: GlobalUser) -> None:
        user.failed_login_attempts = 0
        user.locked_until = None
        user.last_login_at = datetime.datetime.now(datetime.UTC)
        await db.flush()

    @classmethod
    async def update_profile(
        cls,
        db: AsyncSession,
        user: GlobalUser,
        *,
        full_name: str | None = None,
        phone: str | None = ...,  # type: ignore[assignment]
    ) -> GlobalUser:
        if full_name is not None:
            user.full_name = full_name
        if phone is not ...:
            user.phone = phone
        await db.flush()
        return user

    @classmethod
    async def suspend(cls, db: AsyncSession, user: GlobalUser) -> GlobalUser:
        user.status = UserStatus.DISABLED
        await db.flush()
        return user

    @classmethod
    async def activate(cls, db: AsyncSession, user: GlobalUser) -> GlobalUser:
        user.status = UserStatus.ACTIVE
        user.locked_until = None
        user.failed_login_attempts = 0
        await db.flush()
        return user

    @classmethod
    async def unlock(cls, db: AsyncSession, user: GlobalUser) -> GlobalUser:
        user.locked_until = None
        user.failed_login_attempts = 0
        await db.flush()
        return user

    @classmethod
    async def mark_email_verified(cls, db: AsyncSession, user: GlobalUser) -> GlobalUser:
        user.email_verified_at = datetime.datetime.now(datetime.UTC)
        await db.flush()
        return user

    @classmethod
    async def set_must_change_password(cls, db: AsyncSession, user: GlobalUser, value: bool) -> GlobalUser:
        user.must_change_password = value
        await db.flush()
        return user

    @classmethod
    async def soft_delete(cls, db: AsyncSession, user: GlobalUser) -> GlobalUser:
        user.deleted_at = datetime.datetime.now(datetime.UTC)
        user.status = UserStatus.DISABLED
        await db.flush()
        return user
