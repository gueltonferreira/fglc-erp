"""Phase 2.1 — Tenant Management foundations tests."""

from __future__ import annotations

import asyncio
import uuid

import pytest
from starlette.requests import Request

from app.core.config import settings
from app.core.security import create_access_token
from app.models.tenant import FGLC_TENANT_ID, FGLC_TENANT_SLUG, Tenant
from app.platform.tenancy import metrics
from app.platform.tenancy.context import (
    TenantContext,
    clear_tenant_context,
    get_current_tenant,
    get_tenant_context,
    tenant_context,
)
from app.platform.tenancy.resolver import (
    HEADER_TENANT_SLUG,
    ResolutionSource,
    resolve_tenant_foundation,
    slug_from_host,
    trace_to_context,
)
from app.platform.tenancy.scoping import reject_payload_tenant_override
from app.platform.tenancy.service import TenantResolutionError, ensure_default_tenant
from app.platform.tenancy.spoofing import SpoofingInput, evaluate_spoofing
from app.platform.tenancy.exceptions import TenantScopeViolation, TenantSpoofingError


@pytest.fixture(autouse=True)
def _reset_tenant_metrics():
    metrics.reset()
    yield
    metrics.reset()


@pytest.fixture
def foundations_flags(monkeypatch):
    """Enable foundations with safe FGLC-compatible defaults."""
    monkeypatch.setattr(settings, 'tenant_foundations_enabled', True)
    monkeypatch.setattr(settings, 'tenant_enforcement', False)
    monkeypatch.setattr(settings, 'allow_default_tenant', True)
    monkeypatch.setattr(settings, 'allow_legacy_fglc_auth', True)
    monkeypatch.setattr(settings, 'require_tenant_header', False)
    monkeypatch.setattr(settings, 'require_tenant_claim_match', False)
    monkeypatch.setattr(settings, 'tenant_strict_mode', False)


def _mock_request(
    *,
    path: str = '/api/v1/developments',
    host: str = 'localhost',
    headers: dict[str, str] | None = None,
    query: str = '',
) -> Request:
    merged = {'host': host, **(headers or {})}
    hdrs = [(k.lower().encode(), v.encode()) for k, v in merged.items()]
    scope = {
        'type': 'http',
        'http_version': '1.1',
        'method': 'GET',
        'path': path,
        'raw_path': path.encode(),
        'query_string': query.encode(),
        'headers': hdrs,
        'client': ('127.0.0.1', 12345),
        'server': (host.split(':')[0], 8000),
    }
    return Request(scope)


@pytest.mark.asyncio
async def test_domain_resolution(foundations_flags):
    from app.core.database import AsyncSessionLocal
    from app.core.schema_sync import ensure_database_ready

    await ensure_database_ready()
    async with AsyncSessionLocal() as db:
        await ensure_default_tenant(db)
        request = _mock_request(host='erp.fglc.co.mz')
        trace = await resolve_tenant_foundation(db, request)
        await db.commit()
    assert trace.tenant is not None
    assert trace.tenant.slug == FGLC_TENANT_SLUG
    assert trace.selected_source == ResolutionSource.DOMAIN


@pytest.mark.asyncio
async def test_jwt_resolution(foundations_flags):
    from app.core.database import AsyncSessionLocal
    from app.core.schema_sync import ensure_database_ready

    await ensure_database_ready()
    token = create_access_token(
        'user-1',
        tenant_id=str(FGLC_TENANT_ID),
        tenant_slug=FGLC_TENANT_SLUG,
    )
    async with AsyncSessionLocal() as db:
        await ensure_default_tenant(db)
        request = _mock_request(headers={'Authorization': f'Bearer {token}'})
        trace = await resolve_tenant_foundation(db, request)
        await db.commit()
    assert trace.selected_source == ResolutionSource.JWT_CLAIM
    assert trace.tenant.id == FGLC_TENANT_ID


@pytest.mark.asyncio
async def test_fglc_fallback_when_allowed(foundations_flags):
    from app.core.database import AsyncSessionLocal
    from app.core.schema_sync import ensure_database_ready

    await ensure_database_ready()
    async with AsyncSessionLocal() as db:
        await ensure_default_tenant(db)
        request = _mock_request()
        trace = await resolve_tenant_foundation(db, request)
        await db.commit()
    assert trace.fallback_used is True
    assert trace.selected_source == ResolutionSource.LEGACY_FALLBACK
    assert trace.tenant.slug == FGLC_TENANT_SLUG
    assert metrics.snapshot().get(metrics.RESOLUTION_FALLBACK, 0) >= 1


@pytest.mark.asyncio
async def test_fallback_blocked_without_allow_default(foundations_flags, monkeypatch):
    from app.core.database import AsyncSessionLocal
    from app.core.schema_sync import ensure_database_ready

    monkeypatch.setattr(settings, 'allow_default_tenant', False)
    monkeypatch.setattr(settings, 'tenant_enforcement', True)
    await ensure_database_ready()
    async with AsyncSessionLocal() as db:
        await ensure_default_tenant(db)
        request = _mock_request()
        with pytest.raises(TenantResolutionError):
            await resolve_tenant_foundation(db, request)


@pytest.mark.asyncio
async def test_domain_jwt_conflict_logged_not_blocked(foundations_flags):
    from app.core.database import AsyncSessionLocal
    from app.core.schema_sync import ensure_database_ready

    await ensure_database_ready()
    other_id = uuid.uuid4()
    token = create_access_token('user-1', tenant_id=str(other_id), tenant_slug='other')
    async with AsyncSessionLocal() as db:
        await ensure_default_tenant(db)
        request = _mock_request(
            host='erp.fglc.co.mz',
            headers={'Authorization': f'Bearer {token}'},
        )
        trace = await resolve_tenant_foundation(db, request)
        await db.commit()
    assert trace.tenant.slug == FGLC_TENANT_SLUG
    assert 'jwt_tenant_id_mismatch' in trace.conflicts
    assert metrics.snapshot().get(metrics.RESOLUTION_CONFLICT, 0) >= 1


@pytest.mark.asyncio
async def test_header_jwt_conflict_blocked_in_strict_mode(foundations_flags, monkeypatch):
    from app.core.database import AsyncSessionLocal
    from app.core.schema_sync import ensure_database_ready

    monkeypatch.setattr(settings, 'tenant_strict_mode', True)
    await ensure_database_ready()
    token = create_access_token(
        'user-1',
        tenant_id=str(FGLC_TENANT_ID),
        tenant_slug=FGLC_TENANT_SLUG,
    )
    async with AsyncSessionLocal() as db:
        await ensure_default_tenant(db)
        request = _mock_request(
            headers={
                'Authorization': f'Bearer {token}',
                HEADER_TENANT_SLUG: 'wrong-slug',
            }
        )
        with pytest.raises(TenantSpoofingError):
            await resolve_tenant_foundation(db, request)


@pytest.mark.asyncio
async def test_nonexistent_tenant_rejected_with_enforcement(foundations_flags, monkeypatch):
    from app.core.database import AsyncSessionLocal
    from app.core.schema_sync import ensure_database_ready

    monkeypatch.setattr(settings, 'tenant_enforcement', True)
    monkeypatch.setattr(settings, 'allow_default_tenant', False)
    await ensure_database_ready()
    async with AsyncSessionLocal() as db:
        await ensure_default_tenant(db)
        request = _mock_request(headers={HEADER_TENANT_SLUG: 'does-not-exist-xyz'})
        with pytest.raises(TenantResolutionError):
            await resolve_tenant_foundation(db, request)


@pytest.mark.asyncio
async def test_suspended_tenant_blocked(foundations_flags, monkeypatch):
    from app.core.database import AsyncSessionLocal
    from app.core.schema_sync import ensure_database_ready

    monkeypatch.setattr(settings, 'tenant_strict_mode', True)
    suspended_id = uuid.uuid4()
    await ensure_database_ready()
    async with AsyncSessionLocal() as db:
        await ensure_default_tenant(db)
        db.add(
            Tenant(
                id=suspended_id,
                slug='suspended-test',
                name='Suspended Test',
                client_pack='generic',
                is_active=False,
            )
        )
        await db.flush()
        request = _mock_request(headers={HEADER_TENANT_SLUG: 'suspended-test'})
        with pytest.raises(TenantResolutionError) as exc:
            await resolve_tenant_foundation(db, request)
        assert exc.value.status_code == 403
        await db.rollback()


@pytest.mark.asyncio
async def test_platform_route_context(foundations_flags):
    from app.core.database import AsyncSessionLocal
    from app.core.schema_sync import ensure_database_ready

    await ensure_database_ready()
    async with AsyncSessionLocal() as db:
        await ensure_default_tenant(db)
        request = _mock_request(path='/api/v1/platform/info')
        trace = await resolve_tenant_foundation(db, request)
        ctx = trace_to_context(trace)
        await db.commit()
    assert trace.is_platform_request is True
    assert ctx.is_platform_request is True


def test_context_cleared_after_request(client, foundations_flags):
    response = client.get('/health')
    assert response.status_code == 200
    assert get_tenant_context() is None


@pytest.mark.asyncio
async def test_concurrent_context_isolation():
    """Two async tasks must not share TenantContext (contextvars isolation)."""
    ctx_a = TenantContext(
        tenant_id=FGLC_TENANT_ID,
        slug='tenant-a',
        client_pack='pack-a',
    )
    ctx_b = TenantContext(
        tenant_id=uuid.uuid4(),
        slug='tenant-b',
        client_pack='pack-b',
    )
    observed: list[str] = []

    async def worker(ctx: TenantContext) -> None:
        with tenant_context(ctx):
            await asyncio.sleep(0.02)
            active = get_current_tenant()
            assert active is not None
            observed.append(active.slug)

    await asyncio.gather(worker(ctx_a), worker(ctx_b))
    assert sorted(observed) == ['tenant-a', 'tenant-b']
    assert get_tenant_context() is None


@pytest.mark.asyncio
async def test_structured_logging_includes_tenant_id(foundations_flags):
    from unittest.mock import patch

    from app.core.database import AsyncSessionLocal
    from app.core.schema_sync import ensure_database_ready

    await ensure_database_ready()
    with patch('app.platform.tenancy.resolver.logger.info') as log_info:
        async with AsyncSessionLocal() as db:
            await ensure_default_tenant(db)
            request = _mock_request(headers={HEADER_TENANT_SLUG: FGLC_TENANT_SLUG})
            await resolve_tenant_foundation(db, request)
            await db.commit()
    success_calls = [c for c in log_info.call_args_list if c.args[0] == 'tenant_resolution_success']
    assert success_calls
    extra = success_calls[0].kwargs.get('extra') or {}
    assert extra.get('tenant_id') == str(FGLC_TENANT_ID)
    assert extra.get('tenant_slug') == FGLC_TENANT_SLUG
    assert metrics.snapshot().get(metrics.RESOLUTION_SUCCESS, 0) >= 1


def test_payload_tenant_id_rejected(foundations_flags):
    ctx = TenantContext(
        tenant_id=FGLC_TENANT_ID,
        slug=FGLC_TENANT_SLUG,
        client_pack='fglc',
    )
    with tenant_context(ctx):
        with pytest.raises(TenantScopeViolation):
            reject_payload_tenant_override(uuid.uuid4())


def test_spoofing_payload_mismatch_detected(foundations_flags):
    result = evaluate_spoofing(
        SpoofingInput(
            resolved_tenant_id=FGLC_TENANT_ID,
            payload_tenant_id=uuid.uuid4(),
            route='/test',
        )
    )
    assert 'payload_tenant_id_mismatch' in result.conflict_codes
    assert result.blocked is False


def test_fglc_login_compatible(client, foundations_flags):
    response = client.post(
        '/api/v1/auth/login',
        json={'email': 'admin@fglc.com', 'password': 'Admin@123'},
    )
    assert response.status_code == 200
    assert response.json()['access_token']


def test_fglc_health_with_enforcement_off(client, foundations_flags):
    response = client.get('/health')
    assert response.status_code == 200
    assert response.json()['tenant'] == FGLC_TENANT_SLUG


def test_slug_from_host_mapping():
    assert slug_from_host('erp.fglc.co.mz') == FGLC_TENANT_SLUG
    assert slug_from_host('tenant.example.com') == 'tenant'
    assert slug_from_host('localhost') is None


def test_context_clear_explicit():
    ctx = TenantContext(
        tenant_id=FGLC_TENANT_ID,
        slug='fglc',
        client_pack='fglc',
    )
    with tenant_context(ctx):
        assert get_tenant_context() is not None
    clear_tenant_context()
    assert get_tenant_context() is None
