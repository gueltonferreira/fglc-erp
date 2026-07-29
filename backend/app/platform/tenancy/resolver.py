"""Tenant resolution foundation (Phase 2.1)."""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from enum import StrEnum
from uuid import UUID, uuid4

from sqlalchemy.ext.asyncio import AsyncSession
from starlette.requests import Request

from app.core import tenant_flags
from app.core.config import settings
from app.core.security import decode_token
from app.models.tenant import FGLC_TENANT_SLUG, Tenant
from app.platform.tenancy import metrics
from app.platform.tenancy.context import TenantContext
from app.platform.tenancy.service import (
    TenantResolutionError,
    ensure_default_tenant,
    get_tenant_by_id,
    get_tenant_by_slug,
    get_tenant_by_slug_unscoped,
    tenant_to_context,
)
from app.platform.tenancy.spoofing import SpoofingInput, evaluate_spoofing, raise_if_blocked

logger = logging.getLogger(__name__)

HEADER_TENANT_SLUG = 'X-Tenant-Slug'
HEADER_TENANT_ID = 'X-Tenant-Id'
HEADER_CORRELATION = 'X-Correlation-ID'
HEADER_REQUEST_ID = 'X-Request-ID'

PLATFORM_PATH_PREFIXES = (
    '/api/v1/platform/',
    '/health',
    '/docs',
    '/redoc',
    '/openapi.json',
)

QUERY_TENANT_WHITELIST_SUFFIXES = (
    '/platform/branding',
    '/platform/tenants/resolve',
)


class ResolutionSource(StrEnum):
    PLATFORM_ROUTE = 'platform_route'
    DOMAIN = 'domain'
    JWT_CLAIM = 'jwt_claim'
    HEADER = 'header'
    QUERY = 'query'
    LEGACY_FALLBACK = 'legacy_fallback'
    NONE = 'none'


@dataclass(slots=True)
class ResolutionCandidate:
    source: ResolutionSource
    tenant_id: UUID | None = None
    slug: str | None = None


@dataclass(slots=True)
class ResolutionTrace:
    correlation_id: str
    route: str
    is_platform_request: bool = False
    candidates: list[ResolutionCandidate] = field(default_factory=list)
    conflicts: list[str] = field(default_factory=list)
    fallback_used: bool = False
    fallback_reason: str | None = None
    selected_source: ResolutionSource = ResolutionSource.NONE
    tenant: Tenant | None = None


def correlation_id_from_request(request: Request) -> str:
    for header in (HEADER_CORRELATION, HEADER_REQUEST_ID):
        value = (request.headers.get(header) or '').strip()
        if value:
            return value[:128]
    return str(uuid4())


def is_platform_route(path: str) -> bool:
    return any(path.startswith(prefix) for prefix in PLATFORM_PATH_PREFIXES)


def is_query_tenant_allowed(path: str) -> bool:
    return any(path.endswith(suffix) for suffix in QUERY_TENANT_WHITELIST_SUFFIXES)


def slug_from_host(host: str) -> str | None:
    """Best-effort subdomain → slug (tenant_domains table comes in a later phase)."""
    host = (host or '').split(':')[0].strip().lower()
    if not host or host in {'localhost', '127.0.0.1'}:
        return None
    # Known production host mapping until TenantDomain exists
    if host in {'erp.fglc.co.mz', 'fglc.local'}:
        return FGLC_TENANT_SLUG
    parts = host.split('.')
    if len(parts) >= 3 and parts[0] not in {'www', 'api', 'admin', 'erp'}:
        return parts[0]
    return None


def _jwt_hints(request: Request) -> tuple[UUID | None, str | None]:
    auth = (request.headers.get('Authorization') or '').strip()
    if not auth.lower().startswith('bearer '):
        return None, None
    token = auth[7:].strip()
    if not token:
        return None, None
    try:
        payload = decode_token(token)
        if payload.get('type') != 'access':
            return None, None
        tid = payload.get('tenant_id')
        slug = payload.get('tenant_slug')
        tenant_id = UUID(str(tid)) if tid else None
        tenant_slug = str(slug).strip().lower() if slug else None
        return tenant_id, tenant_slug
    except (ValueError, TypeError):
        return None, None


def _header_hints(request: Request) -> tuple[UUID | None, str | None]:
    slug = (request.headers.get(HEADER_TENANT_SLUG) or '').strip().lower() or None
    raw_id = (request.headers.get(HEADER_TENANT_ID) or '').strip() or None
    tenant_id: UUID | None = None
    if raw_id:
        try:
            tenant_id = UUID(raw_id)
        except ValueError as exc:
            raise TenantResolutionError(f'Invalid {HEADER_TENANT_ID} header', status_code=400) from exc
    return tenant_id, slug


def _tenant_status(tenant: Tenant) -> str:
    if tenant.deleted_at is not None:
        return 'terminated'
    if not tenant.is_active:
        return 'suspended'
    return 'active'


async def _load_tenant(
    db: AsyncSession,
    *,
    tenant_id: UUID | None,
    slug: str | None,
) -> Tenant | None:
    if tenant_id is not None:
        row = await db.get(Tenant, tenant_id)
        if row is None or row.deleted_at is not None:
            return None
        return row
    if slug:
        return await get_tenant_by_slug_unscoped(db, slug)
    return None


def _select_candidate(candidates: list[ResolutionCandidate]) -> ResolutionCandidate | None:
    priority = (
        ResolutionSource.JWT_CLAIM,
        ResolutionSource.DOMAIN,
        ResolutionSource.HEADER,
        ResolutionSource.QUERY,
        ResolutionSource.PLATFORM_ROUTE,
        ResolutionSource.LEGACY_FALLBACK,
    )
    by_source = {c.source: c for c in candidates}
    for source in priority:
        cand = by_source.get(source)
        if cand and (cand.tenant_id or cand.slug):
            return cand
    return None


async def resolve_tenant_foundation(
    db: AsyncSession,
    request: Request,
) -> ResolutionTrace:
    """Resolve tenant with trace metadata; enforcement depends on feature flags."""
    trace = ResolutionTrace(
        correlation_id=correlation_id_from_request(request),
        route=request.url.path,
        is_platform_request=is_platform_route(request.url.path),
    )

    jwt_id, jwt_slug = _jwt_hints(request)
    header_id, header_slug = _header_hints(request)
    domain_slug = slug_from_host(request.headers.get('host', ''))
    query_slug = (
        (request.query_params.get('tenant') or '').strip().lower() or None
        if is_query_tenant_allowed(request.url.path)
        else None
    )

    if jwt_id or jwt_slug:
        trace.candidates.append(
            ResolutionCandidate(ResolutionSource.JWT_CLAIM, tenant_id=jwt_id, slug=jwt_slug)
        )
    if domain_slug:
        trace.candidates.append(ResolutionCandidate(ResolutionSource.DOMAIN, slug=domain_slug))
    if header_id or header_slug:
        trace.candidates.append(
            ResolutionCandidate(ResolutionSource.HEADER, tenant_id=header_id, slug=header_slug)
        )
    if query_slug:
        trace.candidates.append(ResolutionCandidate(ResolutionSource.QUERY, slug=query_slug))

    if trace.is_platform_request and not trace.candidates:
        trace.candidates.append(ResolutionCandidate(ResolutionSource.PLATFORM_ROUTE))

    selected = _select_candidate(trace.candidates)
    tenant: Tenant | None = None

    if selected:
        tenant = await _load_tenant(db, tenant_id=selected.tenant_id, slug=selected.slug)
        if tenant is None:
            if tenant_flags.enforcement_enabled() or tenant_flags.strict_mode():
                metrics.increment(metrics.TENANT_MISSING)
                raise TenantResolutionError('Tenant not found', status_code=404)
        else:
            trace.selected_source = selected.source

    if tenant is None and tenant_flags.require_tenant_header():
        metrics.increment(metrics.TENANT_MISSING)
        raise TenantResolutionError('Tenant header required', status_code=400)

    if tenant is None and tenant_flags.allow_default_tenant():
        fallback_slug = settings.default_tenant_slug.strip().lower() or FGLC_TENANT_SLUG
        tenant = await get_tenant_by_slug(db, fallback_slug)
        if tenant is None:
            tenant = await ensure_default_tenant(db)
        trace.fallback_used = True
        trace.fallback_reason = f'default_slug:{fallback_slug}'
        trace.selected_source = ResolutionSource.LEGACY_FALLBACK
        trace.candidates.append(
            ResolutionCandidate(ResolutionSource.LEGACY_FALLBACK, slug=fallback_slug)
        )
        metrics.increment(metrics.RESOLUTION_FALLBACK)
        logger.warning(
            'tenant_resolution_fallback',
            extra={
                'correlation_id': trace.correlation_id,
                'route': trace.route,
                'fallback_slug': fallback_slug,
                'reason': trace.fallback_reason,
            },
        )
    elif tenant is None and tenant_flags.enforcement_enabled():
        metrics.increment(metrics.TENANT_MISSING)
        raise TenantResolutionError('Tenant required', status_code=400)

    if tenant is None:
        metrics.increment(metrics.TENANT_MISSING)
        raise TenantResolutionError('Tenant not resolved', status_code=400)

    status = _tenant_status(tenant)
    if status == 'suspended' and (tenant_flags.enforcement_enabled() or tenant_flags.strict_mode()):
        metrics.increment(metrics.TENANT_SUSPENDED)
        raise TenantResolutionError('Tenant suspended', status_code=403)

    spoof = evaluate_spoofing(
        SpoofingInput(
            resolved_tenant_id=tenant.id,
            resolved_slug=tenant.slug,
            jwt_tenant_id=jwt_id,
            jwt_tenant_slug=jwt_slug,
            header_tenant_id=header_id,
            header_tenant_slug=header_slug,
            domain_tenant_slug=domain_slug,
            route=trace.route,
            correlation_id=trace.correlation_id,
        )
    )
    trace.conflicts = spoof.conflict_codes
    raise_if_blocked(spoof)

    trace.tenant = tenant
    metrics.increment(metrics.RESOLUTION_SUCCESS)
    logger.info(
        'tenant_resolution_success',
        extra={
            'tenant_id': str(tenant.id),
            'tenant_slug': tenant.slug,
            'resolution_source': trace.selected_source.value,
            'correlation_id': trace.correlation_id,
            'route': trace.route,
            'fallback_used': trace.fallback_used,
            'conflicts': trace.conflicts,
            'is_platform_request': trace.is_platform_request,
        },
    )
    return trace


def trace_to_context(trace: ResolutionTrace) -> TenantContext:
    assert trace.tenant is not None
    base = tenant_to_context(trace.tenant)
    return TenantContext(
        tenant_id=base.tenant_id,
        slug=base.slug,
        client_pack=base.client_pack,
        name=base.name,
        tenant_status=_tenant_status(trace.tenant),
        resolution_source=trace.selected_source.value,
        correlation_id=trace.correlation_id,
        is_platform_request=trace.is_platform_request,
        fallback_used=trace.fallback_used,
        conflict_codes=tuple(trace.conflicts),
    )
