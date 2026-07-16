from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_authenticated_user, require_permission
from app.core.database import get_db
from app.core.permissions import PermissionCode
from app.schemas.common import MessageResponse, PaginatedResponse
from app.schemas.user import (
    UserCreate,
    UserProfileResponse,
    UserProfileUpdate,
    UserResetPasswordResponse,
    UserUpdate,
)
from app.services.permission_service import PermissionService
from app.services.user_service import UserAccessError, UserService

router = APIRouter(prefix='/users', tags=['Users'])


async def _to_profile(db: AsyncSession, user) -> UserProfileResponse:
    permissions = await PermissionService.get_user_permissions(db, user)
    return UserProfileResponse(
        id=user.id,
        email=user.email,
        full_name=user.full_name,
        phone=user.phone,
        department=user.department,
        position=user.position,
        is_active=user.is_active,
        is_superuser=user.is_superuser,
        role_id=user.role_id,
        must_change_password=user.must_change_password,
        last_login_at=user.last_login_at,
        locked_until=user.locked_until,
        created_at=user.created_at,
        updated_at=user.updated_at,
        role=user.role,
        permissions=permissions,
    )


@router.get('/me', response_model=UserProfileResponse)
async def read_current_user(
    auth=Depends(get_authenticated_user),
    db: AsyncSession = Depends(get_db),
) -> UserProfileResponse:
    return await _to_profile(db, auth.user)


@router.patch('/me', response_model=UserProfileResponse)
async def update_current_user_profile(
    payload: UserProfileUpdate,
    auth=Depends(get_authenticated_user),
    db: AsyncSession = Depends(get_db),
) -> UserProfileResponse:
    user = await UserService.update_profile(db, auth.user, payload, actor_id=auth.user.id)
    return await _to_profile(db, user)


@router.get('', response_model=PaginatedResponse[UserProfileResponse])
async def list_users(
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=200),
    search: str | None = Query(None, max_length=100),
    _auth=Depends(require_permission(PermissionCode.USERS_VIEW)),
    db: AsyncSession = Depends(get_db),
):
    users, total = await UserService.list(db, skip=skip, limit=limit, search=search)
    items = [await _to_profile(db, user) for user in users]
    return PaginatedResponse(items=items, total=total, skip=skip, limit=limit)


@router.get('/{user_id}', response_model=UserProfileResponse)
async def get_user(
    user_id: UUID,
    _auth=Depends(require_permission(PermissionCode.USERS_VIEW)),
    db: AsyncSession = Depends(get_db),
):
    user = await UserService.get_by_id(db, user_id)
    if not user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail='Utilizador não encontrado')
    return await _to_profile(db, user)


@router.post('', response_model=UserProfileResponse, status_code=status.HTTP_201_CREATED)
async def create_user(
    payload: UserCreate,
    auth=Depends(require_permission(PermissionCode.USERS_CREATE)),
    db: AsyncSession = Depends(get_db),
):
    from app.models.rbac import Role
    from app.platform.customer_guard import reject_platform_admin_role_assignment

    existing = await UserService.get_by_email(db, payload.email)
    if existing:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail='E-mail já registado')
    if payload.role_id:
        role = await db.get(Role, payload.role_id)
        reject_platform_admin_role_assignment(
            target_role_code=role.code if role else None,
            actor_role_code=auth.role_code,
        )
    user = await UserService.create(db, payload, actor_id=auth.user.id)
    return await _to_profile(db, user)


@router.patch('/{user_id}', response_model=UserProfileResponse)
async def update_user(
    user_id: UUID,
    payload: UserUpdate,
    auth=Depends(require_permission(PermissionCode.USERS_UPDATE)),
    db: AsyncSession = Depends(get_db),
):
    user = await UserService.get_by_id(db, user_id)
    if not user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail='Utilizador não encontrado')
    try:
        password = payload.password
        update_data = payload.model_copy(update={'password': None})
        if payload.role_id:
            from app.models.rbac import Role
            from app.platform.customer_guard import reject_platform_admin_role_assignment

            role = await db.get(Role, payload.role_id)
            reject_platform_admin_role_assignment(
                target_role_code=role.code if role else None,
                actor_role_code=auth.role_code,
            )
        user = await UserService.update(
            db,
            user,
            update_data,
            password=password,
            actor_id=auth.user.id,
        )
    except UserAccessError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from exc
    return await _to_profile(db, user)


@router.post('/{user_id}/reset-password', response_model=UserResetPasswordResponse)
async def reset_user_password(
    user_id: UUID,
    auth=Depends(require_permission(PermissionCode.USERS_UPDATE)),
    db: AsyncSession = Depends(get_db),
):
    user = await UserService.get_by_id(db, user_id)
    if not user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail='Utilizador não encontrado')
    try:
        temporary_password = await UserService.reset_password(db, user, actor_id=auth.user.id)
    except UserAccessError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from exc
    return UserResetPasswordResponse(temporary_password=temporary_password)


@router.delete('/{user_id}', response_model=MessageResponse)
async def delete_user(
    user_id: UUID,
    auth=Depends(require_permission(PermissionCode.USERS_DELETE)),
    db: AsyncSession = Depends(get_db),
):
    user = await UserService.get_by_id(db, user_id)
    if not user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail='Utilizador não encontrado')
    try:
        await UserService.soft_delete(db, user, actor_id=auth.user.id)
    except UserAccessError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from exc
    return MessageResponse(message='Utilizador eliminado')
