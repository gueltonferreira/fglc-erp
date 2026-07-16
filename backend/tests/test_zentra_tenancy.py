"""Multi-tenancy and platform API tests."""

from __future__ import annotations

import pytest

from app.models.tenant import FGLC_TENANT_ID, FGLC_TENANT_SLUG
from app.platform.plugins import ExtensionPoint, clear_hooks, list_hooks, register_hook
from app.platform.tenancy.context import TenantContext, tenant_context
from app.platform.tenancy.service import ensure_default_tenant, resolve_tenant


@pytest.mark.asyncio
async def test_ensure_default_tenant_idempotent():
    from app.core.database import AsyncSessionLocal
    from app.core.schema_sync import ensure_database_ready

    await ensure_database_ready()
    async with AsyncSessionLocal() as db:
        a = await ensure_default_tenant(db)
        b = await ensure_default_tenant(db)
        await db.commit()
    assert a.id == FGLC_TENANT_ID
    assert b.id == a.id
    assert a.slug == FGLC_TENANT_SLUG
    assert a.client_pack == 'fglc'


@pytest.mark.asyncio
async def test_resolve_tenant_by_slug():
    from app.core.database import AsyncSessionLocal
    from app.core.schema_sync import ensure_database_ready

    await ensure_database_ready()
    async with AsyncSessionLocal() as db:
        await ensure_default_tenant(db)
        tenant = await resolve_tenant(db, slug='fglc')
        await db.commit()
    assert tenant.id == FGLC_TENANT_ID


def test_extension_point_registry():
    clear_hooks(ExtensionPoint.SEED_CONFIG)

    def _seed():
        return {'ok': True}

    register_hook(ExtensionPoint.SEED_CONFIG, _seed, owner='test.pack')
    listed = list_hooks(ExtensionPoint.SEED_CONFIG)
    assert 'test.pack' in listed[str(ExtensionPoint.SEED_CONFIG)]
    clear_hooks(ExtensionPoint.SEED_CONFIG)


def test_tenant_context_manager():
    ctx = TenantContext(
        tenant_id=FGLC_TENANT_ID,
        slug='fglc',
        client_pack='fglc',
        name='FGLC ERP',
    )
    with tenant_context(ctx) as active:
        assert active.slug == 'fglc'


def test_platform_info_endpoint(client):
    response = client.get('/api/v1/platform/info')
    assert response.status_code == 200
    body = response.json()
    assert body['platform'] == 'zentra'
    assert body['active_client_pack'] == 'fglc'
    assert body['default_tenant_slug'] == 'fglc'


def test_platform_branding_endpoint(client):
    response = client.get('/api/v1/platform/branding?tenant=fglc')
    assert response.status_code == 200
    body = response.json()
    assert body['tenant_slug'] == 'fglc'
    assert body['trade_name']
    assert body['primary_color']


def test_platform_resolve_tenant(client):
    response = client.get('/api/v1/platform/tenants/resolve?slug=fglc')
    assert response.status_code == 200
    body = response.json()
    assert body['slug'] == 'fglc'
    assert body['id'] == str(FGLC_TENANT_ID)


def test_health_includes_tenant(client):
    response = client.get('/health')
    assert response.status_code == 200
    body = response.json()
    assert body['platform'] == 'zentra'
    assert body['tenant'] == 'fglc'


def test_login_still_works_for_fglc(client):
    response = client.post(
        '/api/v1/auth/login',
        json={'email': 'admin@fglc.com', 'password': 'Admin@123'},
    )
    assert response.status_code == 200
    assert response.json()['access_token']
