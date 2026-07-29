"""Tenant request context — request-scoped via contextvars (never global mutable state)."""

from __future__ import annotations

from contextlib import contextmanager
from contextvars import ContextVar, Token
from dataclasses import dataclass, replace
from typing import Iterator
from uuid import UUID


@dataclass(frozen=True, slots=True)
class TenantContext:
    """Immutable tenant isolation context for a single HTTP request or task."""

    tenant_id: UUID
    slug: str
    client_pack: str
    name: str = ''
    tenant_status: str = 'active'
    resolution_source: str = 'unknown'
    correlation_id: str = ''
    is_platform_request: bool = False
    authenticated_user_id: UUID | None = None
    membership_id: UUID | None = None
    is_support_session: bool = False
    fallback_used: bool = False
    conflict_codes: tuple[str, ...] = ()


_tenant_ctx: ContextVar[TenantContext | None] = ContextVar('zentra_tenant', default=None)


def get_tenant_context() -> TenantContext | None:
    return _tenant_ctx.get()


def get_current_tenant() -> TenantContext | None:
    """Alias for blueprint API."""
    return get_tenant_context()


def require_tenant_context() -> TenantContext:
    ctx = _tenant_ctx.get()
    if ctx is None:
        raise RuntimeError(
            'No tenant context is set. Resolve a tenant via middleware, '
            'X-Tenant-Slug header, JWT claim, or set_tenant_context().'
        )
    return ctx


def require_current_tenant() -> TenantContext:
    """Alias for blueprint API."""
    return require_tenant_context()


def set_tenant_context(ctx: TenantContext) -> Token:
    return _tenant_ctx.set(ctx)


def reset_tenant_context(token: Token) -> None:
    _tenant_ctx.reset(token)


def clear_tenant_context() -> None:
    _tenant_ctx.set(None)


def enrich_tenant_context(**updates: object) -> TenantContext | None:
    """Return a new context with selective field updates (immutable pattern)."""
    ctx = get_tenant_context()
    if ctx is None:
        return None
    allowed = {
        'tenant_status',
        'resolution_source',
        'correlation_id',
        'is_platform_request',
        'authenticated_user_id',
        'membership_id',
        'is_support_session',
        'fallback_used',
        'conflict_codes',
        'name',
        'client_pack',
    }
    filtered = {k: v for k, v in updates.items() if k in allowed and v is not None}
    if not filtered:
        return ctx
    new_ctx = replace(ctx, **filtered)
    _tenant_ctx.set(new_ctx)
    return new_ctx


@contextmanager
def tenant_context(ctx: TenantContext) -> Iterator[TenantContext]:
    token = set_tenant_context(ctx)
    try:
        yield ctx
    finally:
        reset_tenant_context(token)


def current_tenant_id() -> UUID | None:
    ctx = get_tenant_context()
    return None if ctx is None else ctx.tenant_id


def get_current_tenant_id() -> UUID | None:
    """Alias for blueprint API."""
    return current_tenant_id()


def is_platform_context() -> bool:
    ctx = get_tenant_context()
    return bool(ctx and ctx.is_platform_request)
