"""Tenant request context — required for hundreds of independent companies."""

from __future__ import annotations

from contextlib import contextmanager
from contextvars import ContextVar, Token
from dataclasses import dataclass
from typing import Iterator
from uuid import UUID


@dataclass(frozen=True, slots=True)
class TenantContext:
    tenant_id: UUID
    slug: str
    client_pack: str
    name: str = ''


_tenant_ctx: ContextVar[TenantContext | None] = ContextVar('zentra_tenant', default=None)


def get_tenant_context() -> TenantContext | None:
    return _tenant_ctx.get()


def require_tenant_context() -> TenantContext:
    ctx = _tenant_ctx.get()
    if ctx is None:
        raise RuntimeError(
            'No tenant context is set. Resolve a tenant via middleware, '
            'X-Tenant-Slug header, JWT claim, or set_tenant_context().'
        )
    return ctx


def set_tenant_context(ctx: TenantContext) -> Token:
    return _tenant_ctx.set(ctx)


def reset_tenant_context(token: Token) -> None:
    _tenant_ctx.reset(token)


def clear_tenant_context() -> None:
    _tenant_ctx.set(None)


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
