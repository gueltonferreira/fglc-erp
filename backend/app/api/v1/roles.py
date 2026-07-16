from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import require_any_permission, require_permission
from app.core.database import get_db
from app.core.permissions import PermissionCode
from app.models.real_estate import Permission
from app.schemas.common import MessageResponse
from app.schemas.role import (
    PermissionResponse,
    RoleCreate,
    RoleDetailResponse,
    RolePermissionsUpdate,
    RoleResponse,
    RoleUpdate,
)
from app.services.role_service import RoleAccessError, RoleService

router = APIRouter(prefix='/roles', tags=['Roles'])


def _role_response(role) -> RoleResponse:
    return RoleResponse(
        id=role.id,
        code=role.code,
        name=role.name,
        description=role.description,
        is_active=role.is_active,
        is_system=role.is_system,
        created_at=role.created_at,
        updated_at=role.updated_at,
    )


def _role_detail(role) -> RoleDetailResponse:
    permissions = [
        PermissionResponse.model_validate(rp.permission)
        for rp in role.role_permissions
        if rp.deleted_at is None and rp.permission.is_active
    ]
    return RoleDetailResponse(
        **_role_response(role).model_dump(),
        permissions=permissions,
    )


@router.get('', response_model=list[RoleResponse])
async def list_roles(
    auth=Depends(
        require_any_permission(
            PermissionCode.USERS_CREATE,
            PermissionCode.USERS_UPDATE,
            PermissionCode.USERS_VIEW,
            PermissionCode.ROLES_MANAGE,
        )
    ),
    db: AsyncSession = Depends(get_db),
) -> list[RoleResponse]:
    from app.core.permissions import RoleCode

    include_platform = auth.role_code == RoleCode.PLATFORM_ADMIN
    roles = await RoleService.list_all(db, include_platform_roles=include_platform)
    return [_role_response(role) for role in roles]


@router.get('/permissions/catalog', response_model=list[PermissionResponse])
async def list_permissions_catalog(
    auth=Depends(require_permission(PermissionCode.ROLES_MANAGE)),
    db: AsyncSession = Depends(get_db),
) -> list[PermissionResponse]:
    from app.core.permissions import PLATFORM_PERMISSION_CODE_VALUES, RoleCode

    result = await db.execute(
        select(Permission)
        .where(Permission.deleted_at.is_(None), Permission.is_active.is_(True))
        .order_by(Permission.module, Permission.code)
    )
    items = list(result.scalars().all())
    if auth.role_code != RoleCode.PLATFORM_ADMIN:
        items = [p for p in items if p.code not in PLATFORM_PERMISSION_CODE_VALUES]
    return [PermissionResponse.model_validate(item) for item in items]


@router.get('/{role_code}', response_model=RoleDetailResponse)
async def get_role(
    role_code: str,
    _auth=Depends(require_permission(PermissionCode.ROLES_MANAGE)),
    db: AsyncSession = Depends(get_db),
) -> RoleDetailResponse:
    role = await RoleService.get_by_code(db, role_code)
    if not role:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail='Perfil não encontrado')
    role = await RoleService.get_by_id(db, role.id)
    return _role_detail(role)


@router.post('', response_model=RoleDetailResponse, status_code=status.HTTP_201_CREATED)
async def create_role(
    payload: RoleCreate,
    auth=Depends(require_permission(PermissionCode.ROLES_MANAGE)),
    db: AsyncSession = Depends(get_db),
):
    try:
        role = await RoleService.create(db, payload, actor_id=auth.user.id)
        role = await RoleService.get_by_id(db, role.id)
    except RoleAccessError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from exc
    return _role_detail(role)


@router.patch('/{role_code}', response_model=RoleDetailResponse)
async def update_role(
    role_code: str,
    payload: RoleUpdate,
    auth=Depends(require_permission(PermissionCode.ROLES_MANAGE)),
    db: AsyncSession = Depends(get_db),
):
    role = await RoleService.get_by_code(db, role_code)
    if not role:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail='Perfil não encontrado')
    try:
        role = await RoleService.update(db, role, payload, actor_id=auth.user.id)
        role = await RoleService.get_by_id(db, role.id)
    except RoleAccessError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from exc
    return _role_detail(role)


@router.put('/{role_code}/permissions', response_model=RoleDetailResponse)
async def update_role_permissions(
    role_code: str,
    payload: RolePermissionsUpdate,
    auth=Depends(require_permission(PermissionCode.ROLES_MANAGE)),
    db: AsyncSession = Depends(get_db),
):
    role = await RoleService.get_by_code(db, role_code)
    if not role:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail='Perfil não encontrado')
    try:
        role = await RoleService.set_permissions(db, role, payload, actor_id=auth.user.id)
    except RoleAccessError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from exc
    return _role_detail(role)


@router.delete('/{role_code}', response_model=MessageResponse)
async def delete_role(
    role_code: str,
    auth=Depends(require_permission(PermissionCode.ROLES_MANAGE)),
    db: AsyncSession = Depends(get_db),
):
    role = await RoleService.get_by_code(db, role_code)
    if not role:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail='Perfil não encontrado')
    try:
        await RoleService.soft_delete(db, role, actor_id=auth.user.id)
    except RoleAccessError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from exc
    return MessageResponse(message='Perfil eliminado')
