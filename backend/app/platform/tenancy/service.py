"""Tenant resolution and bootstrap for Zentra Platform."""

from __future__ import annotations

import logging
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.tenant import FGLC_TENANT_ID, FGLC_TENANT_SLUG, Tenant
from app.platform.tenancy.context import TenantContext

logger = logging.getLogger(__name__)


class TenantResolutionError(Exception):
    def __init__(self, message: str, status_code: int = 404):
        self.message = message
        self.status_code = status_code
        super().__init__(message)


async def ensure_default_tenant(db: AsyncSession) -> Tenant:
    """Idempotently create the bootstrap FGLC tenant."""
    row = await db.get(Tenant, FGLC_TENANT_ID)
    if row is not None and row.deleted_at is None:
        return row

    existing = (
        await db.execute(
            select(Tenant).where(Tenant.slug == FGLC_TENANT_SLUG, Tenant.deleted_at.is_(None))
        )
    ).scalar_one_or_none()
    if existing is not None:
        return existing

    tenant = Tenant(
        id=FGLC_TENANT_ID,
        slug=FGLC_TENANT_SLUG,
        name='FGLC ERP',
        client_pack='fglc',
        is_active=True,
        config={'bootstrap': True},
    )
    db.add(tenant)
    await db.flush()
    logger.info('Bootstrap tenant created: slug=%s id=%s', tenant.slug, tenant.id)
    return tenant


async def get_tenant_by_slug(db: AsyncSession, slug: str) -> Tenant | None:
    return (
        await db.execute(
            select(Tenant).where(
                Tenant.slug == slug.strip().lower(),
                Tenant.deleted_at.is_(None),
                Tenant.is_active.is_(True),
            )
        )
    ).scalar_one_or_none()


async def get_tenant_by_slug_unscoped(db: AsyncSession, slug: str) -> Tenant | None:
    """Load tenant by slug including suspended rows (for status enforcement)."""
    return (
        await db.execute(
            select(Tenant).where(
                Tenant.slug == slug.strip().lower(),
                Tenant.deleted_at.is_(None),
            )
        )
    ).scalar_one_or_none()


async def get_tenant_by_id(db: AsyncSession, tenant_id: UUID) -> Tenant | None:
    row = await db.get(Tenant, tenant_id)
    if row is None or row.deleted_at is not None or not row.is_active:
        return None
    return row


def tenant_to_context(tenant: Tenant) -> TenantContext:
    return TenantContext(
        tenant_id=tenant.id,
        slug=tenant.slug,
        client_pack=tenant.client_pack,
        name=tenant.name,
    )


async def resolve_tenant(
    db: AsyncSession,
    *,
    slug: str | None = None,
    tenant_id: UUID | None = None,
    fallback_slug: str | None = None,
) -> Tenant:
    if tenant_id is not None:
        row = await get_tenant_by_id(db, tenant_id)
        if row is None:
            raise TenantResolutionError(f'Tenant id not found: {tenant_id}')
        return row
    if slug:
        row = await get_tenant_by_slug(db, slug)
        if row is None:
            raise TenantResolutionError(f'Tenant slug not found: {slug}')
        return row
    fallback = (fallback_slug or FGLC_TENANT_SLUG).strip().lower()
    row = await get_tenant_by_slug(db, fallback)
    if row is None:
        row = await ensure_default_tenant(db)
    return row
