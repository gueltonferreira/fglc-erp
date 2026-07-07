from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import require_any_permission, require_permission
from app.core.database import get_db
from app.core.permissions import PermissionCode
from app.schemas.role import RoleDetailResponse, RoleResponse
from app.services.role_service import RoleService

router = APIRouter(prefix="/roles", tags=["Roles"])


@router.get('', response_model=list[RoleResponse])
async def list_roles(
    _auth=Depends(
        require_any_permission(
            PermissionCode.USERS_CREATE,
            PermissionCode.USERS_UPDATE,
            PermissionCode.ROLES_MANAGE,
        )
    ),
    db: AsyncSession = Depends(get_db),
) -> list[RoleResponse]:
    roles = await RoleService.list_all(db)
    return roles


@router.get("/{role_code}", response_model=RoleDetailResponse)
async def get_role(
    role_code: str,
    _: object = Depends(require_permission(PermissionCode.ROLES_MANAGE)),
    db: AsyncSession = Depends(get_db),
) -> RoleDetailResponse:
    role = await RoleService.get_by_code(db, role_code)
    if not role:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Role not found")

    roles = await RoleService.list_all(db)
    role_with_permissions = next((item for item in roles if item.code == role_code), role)
    permissions = [
        role_permission.permission
        for role_permission in role_with_permissions.role_permissions
        if role_permission.permission.is_active
    ]

    return RoleDetailResponse(
        id=role_with_permissions.id,
        code=role_with_permissions.code,
        name=role_with_permissions.name,
        description=role_with_permissions.description,
        is_active=role_with_permissions.is_active,
        created_at=role_with_permissions.created_at,
        updated_at=role_with_permissions.updated_at,
        permissions=permissions,
    )
