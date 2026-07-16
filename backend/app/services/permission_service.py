from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.permissions import customer_permission_codes
from app.models.rbac import Role, RolePermission
from app.models.real_estate import Permission, UserPermission
from app.models.user import User


class PermissionService:
    @staticmethod
    async def get_user_permissions(db: AsyncSession, user: User) -> list[str]:
        # Tenant superuser = full *customer* catalog — never platform capabilities.
        if user.is_superuser:
            return sorted({str(code) for code in customer_permission_codes()})

        permission_codes: set[str] = set()

        if user.role_id:
            role_result = await db.execute(
                select(Permission.code)
                .join(RolePermission, RolePermission.permission_id == Permission.id)
                .where(
                    RolePermission.role_id == user.role_id,
                    RolePermission.deleted_at.is_(None),
                    Permission.is_active.is_(True),
                )
            )
            permission_codes.update(role_result.scalars().all())

        direct_result = await db.execute(
            select(Permission.code)
            .join(UserPermission, UserPermission.permission_id == Permission.id)
            .where(
                UserPermission.user_id == user.id,
                UserPermission.deleted_at.is_(None),
                Permission.is_active.is_(True),
            )
        )
        permission_codes.update(direct_result.scalars().all())

        return sorted(permission_codes)

    @staticmethod
    async def user_has_permission(db: AsyncSession, user: User, permission_code: str) -> bool:
        permissions = await PermissionService.get_user_permissions(db, user)
        return permission_code in permissions

    @staticmethod
    async def user_has_any_permission(
        db: AsyncSession,
        user: User,
        permission_codes: list[str],
    ) -> bool:
        permissions = await PermissionService.get_user_permissions(db, user)
        return any(code in permissions for code in permission_codes)

    @staticmethod
    async def get_user_with_role(db: AsyncSession, user_id: UUID) -> User | None:
        result = await db.execute(
            select(User)
            .options(selectinload(User.role))
            .where(User.id == user_id, User.deleted_at.is_(None))
        )
        return result.scalar_one_or_none()
