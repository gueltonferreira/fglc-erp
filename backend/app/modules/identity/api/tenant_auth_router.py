"""Tenant auth API — /auth/tenants, /auth/select-tenant, /auth/switch-tenant (Phase 2.3)."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_authenticated_user, AuthenticatedUser
from app.core.database import get_db
from app.core import tenant_flags
from app.modules.identity.schemas.identity import TenantListItem, SelectTenantRequest, TokensResponse
from app.modules.identity.services.dual_identity_service import DualIdentityService
from app.modules.identity.services.tenant_selection_service import TenantSelectionService

router = APIRouter(prefix="/auth", tags=["auth-tenants"])


@router.get("/tenants", response_model=list[TenantListItem])
async def list_tenants(
    auth: AuthenticatedUser = Depends(get_authenticated_user),
    db: AsyncSession = Depends(get_db),
):
    if not tenant_flags.global_identity_enabled():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Not available")

    global_user = await DualIdentityService.get_global_user_for_legacy(db, auth.user.id)
    if global_user is None:
        if tenant_flags.legacy_user_fallback_enabled():
            return []
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Global identity not linked")

    tenants = await TenantSelectionService.list_available_tenants(db, global_user.id)
    return tenants


@router.post("/select-tenant", response_model=TokensResponse)
async def select_tenant(
    body: SelectTenantRequest,
    auth: AuthenticatedUser = Depends(get_authenticated_user),
    db: AsyncSession = Depends(get_db),
):
    if not tenant_flags.global_identity_enabled():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Not available")

    global_user = await DualIdentityService.get_global_user_for_legacy(db, auth.user.id)
    if global_user is None:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Global identity not linked")

    try:
        result = await TenantSelectionService.build_tenant_tokens(
            db, global_user_id=global_user.id, tenant_id=body.tenant_id
        )
        return result
    except PermissionError as e:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(e))


@router.post("/switch-tenant", response_model=TokensResponse)
async def switch_tenant(
    body: SelectTenantRequest,
    auth: AuthenticatedUser = Depends(get_authenticated_user),
    db: AsyncSession = Depends(get_db),
):
    if not tenant_flags.allow_tenant_switching():
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Tenant switching not enabled")

    global_user = await DualIdentityService.get_global_user_for_legacy(db, auth.user.id)
    if global_user is None:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Global identity not linked")

    try:
        result = await TenantSelectionService.switch_tenant(
            db, global_user_id=global_user.id, target_tenant_id=body.tenant_id
        )
        return result
    except PermissionError as e:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(e))


@router.get("/session-context")
async def session_context(
    auth: AuthenticatedUser = Depends(get_authenticated_user),
    db: AsyncSession = Depends(get_db),
):
    """Return current session context (legacy + global identity info)."""
    from app.platform.tenancy.context import get_tenant_context

    ctx = get_tenant_context()
    base = {
        "legacy_user_id": str(auth.user.id),
        "legacy_role": auth.role_code,
        "tenant_id": str(auth.user.tenant_id) if hasattr(auth.user, "tenant_id") else None,
        "global_identity_enabled": tenant_flags.global_identity_enabled(),
    }

    if tenant_flags.global_identity_enabled():
        global_user = await DualIdentityService.get_global_user_for_legacy(db, auth.user.id)
        if global_user:
            base["global_user_id"] = str(global_user.id)
            base["global_user_email"] = global_user.email

    if ctx:
        base["resolved_tenant_id"] = str(ctx.tenant_id) if ctx.tenant_id else None
        base["resolved_tenant_slug"] = ctx.slug

    return base
