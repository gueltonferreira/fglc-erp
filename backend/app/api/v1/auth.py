from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_authenticated_user, get_current_user
from app.core.database import get_db
from app.core.security import decode_token
from app.models.user import User
from app.schemas.auth import LoginRequest, RefreshTokenRequest, TokenResponse
from app.schemas.user import UserProfileResponse
from app.services.auth_service import AuthService
from app.services.permission_service import PermissionService
from app.services.user_service import UserService

router = APIRouter(prefix="/auth", tags=["Authentication"])


@router.post("/login", response_model=TokenResponse)
async def login(credentials: LoginRequest, db: AsyncSession = Depends(get_db)) -> TokenResponse:
    user = await UserService.authenticate(db, credentials.email, credentials.password)
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password",
            headers={"WWW-Authenticate": "Bearer"},
        )

    if not user.role_id and not user.is_superuser:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="User has no assigned role",
        )

    return await AuthService.build_token_response(db, user)


@router.post("/refresh", response_model=TokenResponse)
async def refresh_token(
    body: RefreshTokenRequest,
    db: AsyncSession = Depends(get_db),
) -> TokenResponse:
    try:
        payload = decode_token(body.refresh_token)
        if payload.get("type") != "refresh":
            raise ValueError("Invalid token type")
        user_id = UUID(payload["sub"])
    except (ValueError, KeyError) as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired refresh token",
        ) from exc

    user = await PermissionService.get_user_with_role(db, user_id)
    if not user or not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User not found or inactive",
        )

    return await AuthService.build_token_response(db, user)


@router.get("/me", response_model=UserProfileResponse)
async def get_me(
    auth=Depends(get_authenticated_user),
) -> UserProfileResponse:
    return UserProfileResponse(
        id=auth.user.id,
        email=auth.user.email,
        full_name=auth.user.full_name,
        is_active=auth.user.is_active,
        is_superuser=auth.user.is_superuser,
        role_id=auth.user.role_id,
        created_at=auth.user.created_at,
        updated_at=auth.user.updated_at,
        role=auth.user.role,
        permissions=auth.permissions,
    )


@router.get("/permissions", response_model=list[str])
async def get_my_permissions(
    auth=Depends(get_authenticated_user),
) -> list[str]:
    return auth.permissions


@router.post("/logout")
async def logout(_: User = Depends(get_current_user)) -> dict[str, str]:
    return {"message": "Successfully logged out"}
