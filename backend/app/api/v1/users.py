from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_authenticated_user, require_permission
from app.core.database import get_db
from app.core.permissions import PermissionCode
from app.schemas.common import MessageResponse, PaginatedResponse
from app.schemas.user import UserCreate, UserProfileResponse, UserUpdate
from app.services.permission_service import PermissionService
from app.services.user_service import UserService

router = APIRouter(prefix='/users', tags=['Users'])


async def _to_profile(db: AsyncSession, user) -> UserProfileResponse:
    permissions = await PermissionService.get_user_permissions(db, user)
    return UserProfileResponse(
        id=user.id,
        email=user.email,
        full_name=user.full_name,
        is_active=user.is_active,
        is_superuser=user.is_superuser,
        role_id=user.role_id,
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
    _auth=Depends(require_permission(PermissionCode.USERS_CREATE)),
    db: AsyncSession = Depends(get_db),
):
    existing = await UserService.get_by_email(db, payload.email)
    if existing:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail='E-mail já registado')
    user = await UserService.create(db, payload)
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
    if user.id == auth.user.id and payload.is_active is False:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail='Não pode desativar a sua própria conta')
    password = payload.password
    update_data = payload.model_copy(update={'password': None})
    user = await UserService.update(db, user, update_data, password=password)
    return await _to_profile(db, user)


@router.delete('/{user_id}', response_model=MessageResponse)
async def delete_user(
    user_id: UUID,
    auth=Depends(require_permission(PermissionCode.USERS_DELETE)),
    db: AsyncSession = Depends(get_db),
):
    if user_id == auth.user.id:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail='Não pode eliminar a sua própria conta')
    user = await UserService.get_by_id(db, user_id)
    if not user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail='Utilizador não encontrado')
    await UserService.soft_delete(db, user)
    return MessageResponse(message='Utilizador eliminado')
