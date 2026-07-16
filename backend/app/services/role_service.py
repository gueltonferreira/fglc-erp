import re
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.audit_service import AuditService
from app.core.permissions import ROLE_PERMISSIONS, RoleCode
from app.core.uam_constants import SYSTEM_ROLE_CODES
from app.models.rbac import Role, RolePermission
from app.models.real_estate import Permission
from app.schemas.role import RoleCreate, RolePermissionsUpdate, RoleUpdate


class RoleAccessError(HTTPException):
    def __init__(self, detail: str, *, status_code: int = status.HTTP_400_BAD_REQUEST) -> None:
        super().__init__(status_code=status_code, detail=detail)


class RoleService:
    @staticmethod
    def _slugify_code(value: str) -> str:
        code = re.sub(r'[^a-z0-9_]+', '_', value.strip().lower())
        return code.strip('_')

    @staticmethod
    async def get_by_code(db: AsyncSession, code: str) -> Role | None:
        result = await db.execute(
            select(Role).where(Role.code == code, Role.deleted_at.is_(None))
        )
        return result.scalar_one_or_none()

    @staticmethod
    async def get_by_id(db: AsyncSession, role_id: UUID) -> Role | None:
        result = await db.execute(
            select(Role)
            .options(selectinload(Role.role_permissions).selectinload(RolePermission.permission))
            .where(Role.id == role_id, Role.deleted_at.is_(None))
        )
        return result.scalar_one_or_none()

    @staticmethod
    async def list_all(
        db: AsyncSession,
        *,
        include_inactive: bool = False,
        include_platform_roles: bool = False,
    ) -> list[Role]:
        query = (
            select(Role)
            .options(selectinload(Role.role_permissions).selectinload(RolePermission.permission))
            .where(Role.deleted_at.is_(None))
            .order_by(Role.name)
        )
        if not include_inactive:
            query = query.where(Role.is_active.is_(True))
        if not include_platform_roles:
            query = query.where(Role.code != RoleCode.PLATFORM_ADMIN)
        result = await db.execute(query)
        return list(result.scalars().all())

    @staticmethod
    async def get_role_permission_codes(db: AsyncSession, role_id) -> list[str]:
        result = await db.execute(
            select(Permission.code)
            .join(RolePermission, RolePermission.permission_id == Permission.id)
            .where(
                RolePermission.role_id == role_id,
                RolePermission.deleted_at.is_(None),
                Permission.is_active.is_(True),
            )
        )
        return list(result.scalars().all())

    @staticmethod
    async def create(
        db: AsyncSession,
        data: RoleCreate,
        *,
        actor_id: UUID | None = None,
    ) -> Role:
        code = RoleService._slugify_code(data.code)
        if code in SYSTEM_ROLE_CODES:
            raise RoleAccessError('Código reservado para perfis de sistema')
        existing = await RoleService.get_by_code(db, code)
        if existing:
            raise RoleAccessError('Código de perfil já existe', status_code=status.HTTP_409_CONFLICT)
        role = Role(
            code=code,
            name=data.name.strip(),
            description=data.description,
            is_active=True,
            is_system=False,
        )
        db.add(role)
        await db.flush()
        await AuditService.log(
            db,
            user_id=actor_id,
            action='role.create',
            entity_name='role',
            entity_id=role.id,
            new_values={'code': role.code, 'name': role.name},
        )
        return role

    @staticmethod
    async def update(
        db: AsyncSession,
        role: Role,
        data: RoleUpdate,
        *,
        actor_id: UUID | None = None,
    ) -> Role:
        if role.is_system and data.is_active is False:
            raise RoleAccessError('Perfis de sistema não podem ser desactivados')
        updates = data.model_dump(exclude_unset=True)
        for field, value in updates.items():
            setattr(role, field, value)
        await db.flush()
        await AuditService.log(
            db,
            user_id=actor_id,
            action='role.update',
            entity_name='role',
            entity_id=role.id,
            new_values=updates,
        )
        return role

    @staticmethod
    async def soft_delete(db: AsyncSession, role: Role, *, actor_id: UUID | None = None) -> None:
        if role.is_system:
            raise RoleAccessError('Perfis de sistema não podem ser eliminados')
        role.soft_delete()
        role.is_active = False
        await db.flush()
        await AuditService.log(
            db,
            user_id=actor_id,
            action='role.delete',
            entity_name='role',
            entity_id=role.id,
            old_values={'code': role.code, 'name': role.name},
        )

    @staticmethod
    async def set_permissions(
        db: AsyncSession,
        role: Role,
        payload: RolePermissionsUpdate,
        *,
        actor_id: UUID | None = None,
    ) -> Role:
        if role.is_system:
            raise RoleAccessError(
                'Permissões de perfis de sistema são geridas pelo catálogo oficial. Crie um perfil personalizado.'
            )
        requested = set(payload.permission_codes)
        from app.core.permissions import is_platform_permission

        forbidden = {c for c in requested if is_platform_permission(c)}
        if forbidden:
            raise RoleAccessError(
                'Permissões de plataforma Zentra não podem ser atribuídas a perfis '
                f'de cliente: {", ".join(sorted(forbidden))}',
                status_code=status.HTTP_403_FORBIDDEN,
            )
        result = await db.execute(
            select(Permission).where(
                Permission.code.in_(requested),
                Permission.is_active.is_(True),
                Permission.deleted_at.is_(None),
            )
        )
        permissions = list(result.scalars().all())
        found = {p.code for p in permissions}
        missing = requested - found
        if missing:
            raise RoleAccessError(f'Permissões inválidas: {", ".join(sorted(missing))}')

        existing = (
            await db.execute(
                select(RolePermission).where(
                    RolePermission.role_id == role.id,
                    RolePermission.deleted_at.is_(None),
                )
            )
        ).scalars().all()
        existing_by_perm = {rp.permission_id: rp for rp in existing}
        target_ids = {p.id for p in permissions}

        for rp in existing:
            if rp.permission_id not in target_ids:
                rp.soft_delete()

        for permission in permissions:
            if permission.id not in existing_by_perm:
                db.add(RolePermission(role_id=role.id, permission_id=permission.id))
            else:
                link = existing_by_perm[permission.id]
                if link.deleted_at is not None:
                    link.deleted_at = None

        await db.flush()
        await AuditService.log(
            db,
            user_id=actor_id,
            action='role.permissions_update',
            entity_name='role',
            entity_id=role.id,
            new_values={'permission_codes': sorted(requested)},
        )
        return await RoleService.get_by_id(db, role.id)

    @staticmethod
    def system_permission_codes(role_code: str) -> list[str]:
        try:
            return [str(code) for code in ROLE_PERMISSIONS.get(RoleCode(role_code), [])]
        except ValueError:
            return []
