from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.rbac import Role, RolePermission
from app.models.real_estate import Permission


class RoleService:
    @staticmethod
    async def get_by_code(db: AsyncSession, code: str) -> Role | None:
        result = await db.execute(select(Role).where(Role.code == code))
        return result.scalar_one_or_none()

    @staticmethod
    async def list_all(db: AsyncSession) -> list[Role]:
        result = await db.execute(
            select(Role)
            .options(selectinload(Role.role_permissions).selectinload(RolePermission.permission))
            .where(Role.is_active.is_(True))
            .order_by(Role.name)
        )
        return list(result.scalars().all())

    @staticmethod
    async def get_role_permission_codes(db: AsyncSession, role_id) -> list[str]:
        result = await db.execute(
            select(Permission.code)
            .join(RolePermission, RolePermission.permission_id == Permission.id)
            .where(RolePermission.role_id == role_id, Permission.is_active.is_(True))
        )
        return list(result.scalars().all())
