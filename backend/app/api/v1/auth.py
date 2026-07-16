from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_authenticated_user, get_current_user
from app.core.database import get_db
from app.core.security import decode_token
from app.models.user import User
from app.schemas.auth import ChangePasswordRequest, LoginRequest, RefreshTokenRequest, TokenResponse
from app.schemas.user import UserProfileResponse
from app.services.auth_service import AuthService
from app.services.permission_service import PermissionService
from app.services.user_service import UserAccessError, UserService
from app.schemas.user import validate_password_strength

router = APIRouter(prefix='/auth', tags=['Authentication'])


@router.post('/login', response_model=TokenResponse)
async def login(credentials: LoginRequest, db: AsyncSession = Depends(get_db)) -> TokenResponse:
    user = await UserService.get_by_email(db, credentials.email)
    if user and UserService.is_locked(user):
        raise HTTPException(
            status_code=status.HTTP_423_LOCKED,
            detail='Conta temporariamente bloqueada por tentativas inválidas. Tente novamente mais tarde.',
        )

    user = await UserService.authenticate(db, credentials.email, credentials.password)
    if not user:
        existing = await UserService.get_by_email(db, credentials.email)
        if existing is not None:
            await db.commit()
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail='E-mail ou palavra-passe inválidos',
            headers={'WWW-Authenticate': 'Bearer'},
        )

    if not user.role_id and not user.is_superuser:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail='Utilizador sem perfil atribuído',
        )

    return await AuthService.build_token_response(db, user)


@router.post('/change-password')
async def change_password(
    payload: ChangePasswordRequest,
    auth=Depends(get_authenticated_user),
    db: AsyncSession = Depends(get_db),
) -> dict[str, str]:
    try:
        validate_password_strength(payload.new_password)
        await UserService.change_password(
            db,
            auth.user,
            current_password=payload.current_password,
            new_password=payload.new_password,
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)) from exc
    except UserAccessError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from exc
    return {'message': 'Palavra-passe actualizada'}


@router.post('/refresh', response_model=TokenResponse)
async def refresh_token(
    body: RefreshTokenRequest,
    db: AsyncSession = Depends(get_db),
) -> TokenResponse:
    try:
        payload = decode_token(body.refresh_token)
        if payload.get('type') != 'refresh':
            raise ValueError('Invalid token type')
        user_id = UUID(payload['sub'])
    except (ValueError, KeyError) as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail='Invalid or expired refresh token',
        ) from exc

    user = await PermissionService.get_user_with_role(db, user_id)
    if not user or not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail='User not found or inactive',
        )

    return await AuthService.build_token_response(db, user)


@router.get('/me', response_model=UserProfileResponse)
async def get_me(
    auth=Depends(get_authenticated_user),
) -> UserProfileResponse:
    return UserProfileResponse(
        id=auth.user.id,
        email=auth.user.email,
        full_name=auth.user.full_name,
        phone=auth.user.phone,
        department=auth.user.department,
        position=auth.user.position,
        is_active=auth.user.is_active,
        is_superuser=auth.user.is_superuser,
        role_id=auth.user.role_id,
        must_change_password=auth.user.must_change_password,
        last_login_at=auth.user.last_login_at,
        locked_until=auth.user.locked_until,
        created_at=auth.user.created_at,
        updated_at=auth.user.updated_at,
        role=auth.user.role,
        permissions=auth.permissions,
    )


@router.get('/permissions', response_model=list[str])
async def get_my_permissions(
    auth=Depends(get_authenticated_user),
) -> list[str]:
    return auth.permissions


@router.post('/logout')
async def logout(_: User = Depends(get_current_user)) -> dict[str, str]:
    return {'message': 'Successfully logged out'}
