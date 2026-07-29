from collections.abc import Callable
from dataclasses import dataclass
from uuid import UUID

from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.permissions import PermissionCode, RoleCode, is_platform_permission
from app.core.security import decode_token
from app.models.user import User
from app.services.permission_service import PermissionService

security_scheme = HTTPBearer(auto_error=False)

_AUTH_STATE_KEY = 'authenticated_user'
_INVALID_TOKEN_VALUES = frozenset({'', 'undefined', 'null'})


@dataclass
class AuthenticatedUser:
    user: User
    permissions: list[str]
    role_code: str | None


def _get_cached_auth(request: Request) -> AuthenticatedUser | None:
    return getattr(request.state, _AUTH_STATE_KEY, None)


def _cache_auth(request: Request, auth: AuthenticatedUser) -> AuthenticatedUser:
    setattr(request.state, _AUTH_STATE_KEY, auth)
    return auth


async def get_current_user(
    request: Request,
    credentials: HTTPAuthorizationCredentials | None = Depends(security_scheme),
    db: AsyncSession = Depends(get_db),
) -> User:
    auth = await get_authenticated_user(request, credentials, db)
    return auth.user


async def get_authenticated_user(
    request: Request,
    credentials: HTTPAuthorizationCredentials | None = Depends(security_scheme),
    db: AsyncSession = Depends(get_db),
) -> AuthenticatedUser:
    cached = _get_cached_auth(request)
    if cached is not None:
        return cached

    auth = await _resolve_authenticated_user(credentials, db)
    return _cache_auth(request, auth)


async def _resolve_authenticated_user(
    credentials: HTTPAuthorizationCredentials | None,
    db: AsyncSession,
) -> AuthenticatedUser:
    if credentials is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Not authenticated",
            headers={"WWW-Authenticate": "Bearer"},
        )

    token = credentials.credentials.strip()
    if token in _INVALID_TOKEN_VALUES:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Not authenticated",
            headers={"WWW-Authenticate": "Bearer"},
        )

    try:
        payload = decode_token(token)
        token_type = payload.get("type")
        if token_type != "access":
            raise ValueError("Invalid token type")
        user_id = UUID(str(payload["sub"]))
    except (ValueError, KeyError, TypeError) as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired token",
            headers={"WWW-Authenticate": "Bearer"},
        ) from exc

    user = await PermissionService.get_user_with_role(db, user_id)
    if user is None or not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User not found or inactive",
            headers={"WWW-Authenticate": "Bearer"},
        )

    from app.core import tenant_flags
    from app.platform.tenancy.context import enrich_tenant_context, get_tenant_context
    from app.platform.tenancy.spoofing import SpoofingInput, evaluate_spoofing, raise_if_blocked

    ctx = get_tenant_context()
    if ctx is not None and getattr(user, 'tenant_id', None) is not None:
        if user.tenant_id != ctx.tenant_id and not user.is_superuser:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="User does not belong to the active tenant",
            )
    token_tenant = payload.get('tenant_id')
    if token_tenant and str(user.tenant_id) != str(token_tenant) and not user.is_superuser:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token tenant mismatch",
            headers={"WWW-Authenticate": "Bearer"},
        )

    if tenant_flags.foundations_enabled() and ctx is not None:
        jwt_tid = None
        try:
            jwt_tid = UUID(str(token_tenant)) if token_tenant else None
        except (ValueError, TypeError):
            jwt_tid = None
        spoof = evaluate_spoofing(
            SpoofingInput(
                resolved_tenant_id=ctx.tenant_id,
                resolved_slug=ctx.slug,
                jwt_tenant_id=jwt_tid,
                jwt_tenant_slug=str(payload.get('tenant_slug') or '') or None,
                route='auth',
                correlation_id=ctx.correlation_id,
            )
        )
        if tenant_flags.require_tenant_claim_match() or tenant_flags.strict_mode():
            raise_if_blocked(spoof)
        enrich_tenant_context(
            authenticated_user_id=user.id,
            conflict_codes=tuple(dict.fromkeys((*ctx.conflict_codes, *spoof.conflict_codes))),
        )
    elif tenant_flags.foundations_enabled():
        enrich_tenant_context(authenticated_user_id=user.id)

    permissions = await PermissionService.get_user_permissions(db, user)
    role_code = user.role.code if user.role else None

    return AuthenticatedUser(user=user, permissions=permissions, role_code=role_code)


async def get_current_superuser(current_user: User = Depends(get_current_user)) -> User:
    if not current_user.is_superuser:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Insufficient permissions",
        )
    return current_user


def require_permission(permission_code: str | PermissionCode) -> Callable:
    required = str(permission_code)

    async def permission_checker(
        auth: AuthenticatedUser = Depends(get_authenticated_user),
    ) -> AuthenticatedUser:
        # Tenant superuser never bypasses Zentra platform permissions.
        if auth.user.is_superuser and not is_platform_permission(required):
            return auth
        if required not in auth.permissions:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Permission denied: {required}",
            )
        return auth

    return permission_checker


def require_any_permission(*permission_codes: str | PermissionCode) -> Callable:
    allowed = {str(code) for code in permission_codes}

    async def permission_checker(
        auth: AuthenticatedUser = Depends(get_authenticated_user),
    ) -> AuthenticatedUser:
        if auth.user.is_superuser and not any(is_platform_permission(code) for code in allowed):
            return auth
        if not any(code in auth.permissions for code in allowed):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Permission denied",
            )
        return auth

    return permission_checker


def require_role(*role_codes: RoleCode | str) -> Callable:
    allowed = {str(code) for code in role_codes}
    platform_only = allowed == {RoleCode.PLATFORM_ADMIN}

    async def role_checker(
        auth: AuthenticatedUser = Depends(get_authenticated_user),
    ) -> AuthenticatedUser:
        # Tenant superuser never impersonates PLATFORM_ADMIN.
        if (
            auth.role_code not in allowed
            and not (auth.user.is_superuser and not platform_only)
        ):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Role not authorized",
            )
        return auth

    return role_checker