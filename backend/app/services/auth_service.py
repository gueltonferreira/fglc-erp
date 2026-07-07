from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import create_access_token, create_refresh_token
from app.models.user import User
from app.schemas.auth import TokenResponse
from app.services.permission_service import PermissionService


class AuthService:
    @staticmethod
    async def build_token_response(db: AsyncSession, user: User) -> TokenResponse:
        user = await PermissionService.get_user_with_role(db, user.id)
        if user is None:
            raise ValueError("User not found")

        permissions = await PermissionService.get_user_permissions(db, user)
        role_code = user.role.code if user.role else None

        return TokenResponse(
            access_token=create_access_token(
                user.id,
                role=role_code,
                permissions=permissions,
            ),
            refresh_token=create_refresh_token(user.id),
            token_type="bearer",
            role=role_code,
            permissions=permissions,
        )
