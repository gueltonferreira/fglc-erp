"""Public Zentra Platform APIs — tenant resolution and branding.

Mutating tenant/organization/workspace/licensing operations are denied for
customers and require PLATFORM_ADMIN (FGLC is a tenant, not the platform owner).
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import AuthenticatedUser, get_authenticated_user
from app.core.config import settings
from app.core.database import get_db
from app.core.permissions import PermissionCode, RoleCode
from app.modules.company.services.company_settings_service import CompanySettingsService
from app.platform.customer_guard import raise_customer_forbidden
from app.platform.plugins import list_hooks
from app.platform.registry import get_active_client_id, load_client_pack
from app.platform.tenancy.context import get_tenant_context, tenant_context
from app.platform.tenancy.service import (
    TenantResolutionError,
    resolve_tenant,
    tenant_to_context,
)

router = APIRouter(prefix='/platform', tags=['Zentra Platform'])


class TenantPublicResponse(BaseModel):
    id: str
    slug: str
    name: str
    client_pack: str
    is_active: bool = True


class PlatformInfoResponse(BaseModel):
    platform: str = 'zentra'
    active_client_pack: str
    default_tenant_slug: str
    extension_hooks: dict[str, list[str]] = Field(default_factory=dict)


class BrandingPublicResponse(BaseModel):
    tenant_slug: str
    legal_name: str
    trade_name: str
    logo_url: str | None = None
    favicon_url: str | None = None
    primary_color: str
    secondary_color: str
    accent_color: str | None = None


@router.get('/info', response_model=PlatformInfoResponse)
async def platform_info():
    from app.core.config import settings

    load_client_pack()
    return PlatformInfoResponse(
        active_client_pack=get_active_client_id(),
        default_tenant_slug=settings.default_tenant_slug,
        extension_hooks=list_hooks(),
    )


@router.get('/tenants/resolve', response_model=TenantPublicResponse)
async def resolve_tenant_endpoint(
    slug: str | None = Query(None, description='Tenant slug (e.g. fglc)'),
    db: AsyncSession = Depends(get_db),
):
    ctx = get_tenant_context()
    try:
        tenant = await resolve_tenant(db, slug=slug or (ctx.slug if ctx else None))
        await db.commit()
    except TenantResolutionError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc
    return TenantPublicResponse(
        id=str(tenant.id),
        slug=tenant.slug,
        name=tenant.name,
        client_pack=tenant.client_pack,
        is_active=tenant.is_active,
    )


@router.get('/branding', response_model=BrandingPublicResponse)
async def public_branding(
    tenant: str | None = Query(None, description='Tenant slug override'),
    db: AsyncSession = Depends(get_db),
):
    """Public branding for login screens — no auth, no secrets."""
    ctx = get_tenant_context()
    try:
        if tenant:
            resolved = await resolve_tenant(db, slug=tenant)
            with tenant_context(tenant_to_context(resolved)):
                row = await CompanySettingsService.get_or_create(db)
                await db.commit()
                return BrandingPublicResponse(
                    tenant_slug=resolved.slug,
                    legal_name=row.legal_name,
                    trade_name=row.trade_name,
                    logo_url=row.logo_url,
                    favicon_url=row.favicon_url,
                    primary_color=row.primary_color,
                    secondary_color=row.secondary_color,
                    accent_color=row.accent_color,
                )
        row = await CompanySettingsService.get_or_create(db)
        await db.commit()
        slug = ctx.slug if ctx else 'fglc'
        return BrandingPublicResponse(
            tenant_slug=slug,
            legal_name=row.legal_name,
            trade_name=row.trade_name,
            logo_url=row.logo_url,
            favicon_url=row.favicon_url,
            primary_color=row.primary_color,
            secondary_color=row.secondary_color,
            accent_color=row.accent_color,
        )
    except TenantResolutionError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc


# ── Customer-forbidden platform mutations (explicit contract) ─────────────────


@router.post('/tenants', status_code=403)
async def create_tenant_denied(_auth: AuthenticatedUser = Depends(get_authenticated_user)):
    raise_customer_forbidden('create_tenant')


@router.post('/organizations', status_code=403)
async def create_organization_denied(_auth: AuthenticatedUser = Depends(get_authenticated_user)):
    raise_customer_forbidden('create_organization')


@router.post('/workspaces', status_code=403)
async def create_workspace_denied(_auth: AuthenticatedUser = Depends(get_authenticated_user)):
    raise_customer_forbidden('create_workspace')


@router.post('/organizations/{organization_id}/archive', status_code=403)
async def archive_organization_denied(
    organization_id: str,
    _auth: AuthenticatedUser = Depends(get_authenticated_user),
):
    raise_customer_forbidden('archive_organization')


@router.delete('/organizations/{organization_id}', status_code=403)
async def delete_organization_denied(
    organization_id: str,
    _auth: AuthenticatedUser = Depends(get_authenticated_user),
):
    raise_customer_forbidden('delete_organization')


@router.put('/licensing', status_code=403)
async def modify_licensing_denied(_auth: AuthenticatedUser = Depends(get_authenticated_user)):
    raise_customer_forbidden('modify_licensing')


@router.put('/branding/ownership', status_code=403)
async def modify_branding_ownership_denied(
    _auth: AuthenticatedUser = Depends(get_authenticated_user),
):
    raise_customer_forbidden('modify_branding_ownership')


@router.post('/limits/bypass', status_code=403)
async def bypass_limits_denied(
    _auth: AuthenticatedUser = Depends(get_authenticated_user),
):
    raise_customer_forbidden('bypass_platform_limits')


@router.get('/capabilities')
async def platform_capabilities(
    auth: AuthenticatedUser = Depends(get_authenticated_user),
):
    """Expose whether the current user is platform admin (for UI gating)."""
    is_pa = auth.role_code == RoleCode.PLATFORM_ADMIN
    return {
        'platform': 'zentra',
        'is_platform_admin': is_pa,
        'can_approve_developments': (
            is_pa or PermissionCode.DEVELOPMENTS_APPROVE in auth.permissions
        ),
        'development_create_requires_zentra_approval': settings.enforce_development_create,
        'platform_mutations_allowed': is_pa,
    }
