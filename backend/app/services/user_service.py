import re
import secrets
import string
from datetime import UTC, datetime
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.audit_service import AuditService
from app.core.security import get_password_hash, verify_password
from app.core.uam_constants import (
    ACCOUNT_LOCKOUT_DURATION,
    MAX_FAILED_LOGIN_ATTEMPTS,
    PROTECTED_USER_EMAILS,
)
from app.models.user import User
from app.schemas.user import UserCreate, UserProfileUpdate, UserUpdate


class UserAccessError(HTTPException):
    def __init__(self, detail: str, *, status_code: int = status.HTTP_400_BAD_REQUEST) -> None:
        super().__init__(status_code=status_code, detail=detail)


class UserService:
    @staticmethod
    def _active(query):
        return query.where(User.deleted_at.is_(None))

    @staticmethod
    def assert_mutable(user: User, *, actor_id: UUID | None = None) -> None:
        if user.email.lower() in PROTECTED_USER_EMAILS:
            raise UserAccessError('Conta de sistema protegida')
        if actor_id and user.id == actor_id and not user.is_active:
            raise UserAccessError('Não pode desactivar a sua própria conta')

    @staticmethod
    def generate_temporary_password(length: int = 12) -> str:
        alphabet = string.ascii_letters + string.digits
        while True:
            candidate = ''.join(secrets.choice(alphabet) for _ in range(length))
            if (
                re.search(r'[A-Z]', candidate)
                and re.search(r'[a-z]', candidate)
                and re.search(r'\d', candidate)
            ):
                return candidate

    @staticmethod
    async def get_by_email(
        db: AsyncSession,
        email: str,
        *,
        tenant_id: UUID | None = None,
    ) -> User | None:
        from app.platform.tenancy.context import current_tenant_id

        tid = tenant_id or current_tenant_id()
        query = UserService._active(select(User).where(User.email == email.lower()))
        if tid is not None:
            query = query.where(User.tenant_id == tid)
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
        from app.platform.tenancy.context import current_tenant_id

        query = select(User).options(selectinload(User.role)).order_by(User.full_name)
        query = UserService._active(query)
        tid = current_tenant_id()
        if tid is not None:
            query = query.where(User.tenant_id == tid)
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
        *,
        is_superuser: bool = False,
        role_id=None,
        actor_id: UUID | None = None,
    ) -> User:
        from app.platform.tenancy.context import current_tenant_id, require_tenant_context

        tid = current_tenant_id()
        if tid is None:
            tid = require_tenant_context().tenant_id

        user = User(
            tenant_id=tid,
            email=user_in.email.lower(),
            full_name=user_in.full_name,
            phone=user_in.phone,
            department=user_in.department,
            position=user_in.position,
            hashed_password=get_password_hash(user_in.password),
            is_superuser=is_superuser,
            role_id=role_id or user_in.role_id,
            must_change_password=user_in.must_change_password,
        )
        db.add(user)
        await db.flush()
        await db.refresh(user, attribute_names=['role'])
        await AuditService.log(
            db,
            user_id=actor_id,
            action='user.create',
            entity_name='user',
            entity_id=user.id,
            new_values={
                'email': user.email,
                'full_name': user.full_name,
                'role_id': str(user.role_id) if user.role_id else None,
                'must_change_password': user.must_change_password,
            },
        )
        return user

    @staticmethod
    async def update(
        db: AsyncSession,
        user: User,
        data: UserUpdate,
        *,
        password: str | None = None,
        actor_id: UUID | None = None,
    ) -> User:
        if data.is_active is False:
            UserService.assert_mutable(user, actor_id=actor_id)
        if user.email.lower() in PROTECTED_USER_EMAILS and data.role_id and data.role_id != user.role_id:
            raise UserAccessError('Não é possível alterar o perfil da conta de sistema')

        old_values = {
            'full_name': user.full_name,
            'is_active': user.is_active,
            'role_id': str(user.role_id) if user.role_id else None,
        }
        updates = data.model_dump(exclude_unset=True)
        updates.pop('password', None)
        for field, value in updates.items():
            setattr(user, field, value)
        if password:
            user.hashed_password = get_password_hash(password)
            if data.must_change_password is None:
                user.must_change_password = False
        await db.flush()
        await db.refresh(user, attribute_names=['role'])
        await AuditService.log(
            db,
            user_id=actor_id,
            action='user.update',
            entity_name='user',
            entity_id=user.id,
            old_values=old_values,
            new_values={
                'full_name': user.full_name,
                'is_active': user.is_active,
                'role_id': str(user.role_id) if user.role_id else None,
                'password_changed': bool(password),
            },
        )
        return user

    @staticmethod
    async def update_profile(
        db: AsyncSession,
        user: User,
        data: UserProfileUpdate,
        *,
        actor_id: UUID | None = None,
    ) -> User:
        updates = data.model_dump(exclude_unset=True)
        for field, value in updates.items():
            setattr(user, field, value)
        await db.flush()
        await db.refresh(user, attribute_names=['role'])
        await AuditService.log(
            db,
            user_id=actor_id,
            action='user.profile_update',
            entity_name='user',
            entity_id=user.id,
            new_values={'fields': list(updates.keys())},
        )
        return user

    @staticmethod
    async def reset_password(
        db: AsyncSession,
        user: User,
        *,
        actor_id: UUID | None = None,
    ) -> str:
        UserService.assert_mutable(user)
        temporary_password = UserService.generate_temporary_password()
        user.hashed_password = get_password_hash(temporary_password)
        user.must_change_password = True
        user.failed_login_attempts = 0
        user.locked_until = None
        await db.flush()
        await AuditService.log(
            db,
            user_id=actor_id,
            action='user.password_reset',
            entity_name='user',
            entity_id=user.id,
            new_values={'must_change_password': True},
        )
        return temporary_password

    @staticmethod
    async def change_password(
        db: AsyncSession,
        user: User,
        *,
        current_password: str,
        new_password: str,
    ) -> User:
        if not verify_password(current_password, user.hashed_password):
            raise UserAccessError('Palavra-passe actual incorrecta', status_code=status.HTTP_401_UNAUTHORIZED)
        user.hashed_password = get_password_hash(new_password)
        user.must_change_password = False
        await db.flush()
        await AuditService.log(
            db,
            user_id=user.id,
            action='user.password_change',
            entity_name='user',
            entity_id=user.id,
            new_values={'self_service': True},
        )
        return user

    @staticmethod
    async def soft_delete(db: AsyncSession, user: User, *, actor_id: UUID | None = None) -> None:
        UserService.assert_mutable(user, actor_id=actor_id)
        user.soft_delete()
        user.is_active = False
        await db.flush()
        await AuditService.log(
            db,
            user_id=actor_id,
            action='user.delete',
            entity_name='user',
            entity_id=user.id,
            old_values={'email': user.email, 'full_name': user.full_name},
        )

    @staticmethod
    def is_locked(user: User) -> bool:
        return user.locked_until is not None and user.locked_until > datetime.now(UTC)

    @staticmethod
    async def record_failed_login(db: AsyncSession, user: User) -> None:
        user.failed_login_attempts += 1
        if user.failed_login_attempts >= MAX_FAILED_LOGIN_ATTEMPTS:
            user.locked_until = datetime.now(UTC) + ACCOUNT_LOCKOUT_DURATION
        await db.flush()

    @staticmethod
    async def record_successful_login(db: AsyncSession, user: User) -> None:
        user.failed_login_attempts = 0
        user.locked_until = None
        user.last_login_at = datetime.now(UTC)
        await db.flush()

    @staticmethod
    async def authenticate(db: AsyncSession, email: str, password: str) -> User | None:
        user = await UserService.get_by_email(db, email.lower())
        if not user:
            return None
        if UserService.is_locked(user):
            return None
        if not verify_password(password, user.hashed_password):
            await UserService.record_failed_login(db, user)
            return None
        if not user.is_active:
            return None
        await UserService.record_successful_login(db, user)
        return user
