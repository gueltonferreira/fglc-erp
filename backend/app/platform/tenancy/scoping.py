"""SQL helpers for tenant-scoped queries."""

from __future__ import annotations

from typing import TypeVar
from uuid import UUID

from sqlalchemy import Select
from sqlalchemy.orm import DeclarativeBase

from app.core import tenant_flags
from app.platform.tenancy import metrics
from app.platform.tenancy.context import current_tenant_id, require_tenant_context
from app.platform.tenancy.exceptions import TenantScopeViolation

T = TypeVar('T', bound=DeclarativeBase)


def apply_tenant_filter(stmt: Select, model: type[T], tenant_id: UUID | None = None) -> Select:
    """Restrict a select to one tenant when the model has ``tenant_id``."""
    return apply_tenant_scope(stmt, model, tenant_id=tenant_id)


def apply_tenant_scope(stmt: Select, model: type[T], tenant_id: UUID | None = None) -> Select:
    """Blueprint alias — restrict SELECT to current or explicit tenant."""
    if not hasattr(model, 'tenant_id'):
        return stmt
    tid = tenant_id if tenant_id is not None else current_tenant_id()
    if tid is None:
        tid = require_tenant_context().tenant_id
    return stmt.where(model.tenant_id == tid)


def assert_same_tenant(entity_tenant_id: UUID, *, allow_missing_context: bool = False) -> None:
    try:
        require_tenant_match(entity_tenant_id, allow_missing_context=allow_missing_context)
    except TenantScopeViolation:
        if tenant_flags.foundations_enabled():
            metrics.increment(metrics.SCOPE_VIOLATION)
        raise


def require_tenant_match(
    entity_tenant_id: UUID,
    *,
    allow_missing_context: bool = False,
) -> None:
    """Validate that an entity belongs to the active tenant context."""
    ctx_id = current_tenant_id()
    if ctx_id is None:
        if allow_missing_context:
            return
        require_tenant_context()
        return
    if entity_tenant_id != ctx_id:
        if tenant_flags.foundations_enabled():
            metrics.increment(metrics.SCOPE_VIOLATION)
        raise TenantScopeViolation('Cross-tenant access denied')


def reject_payload_tenant_override(payload_tenant_id: UUID | None) -> None:
    """Payload tenant_id must never override request context when set."""
    if payload_tenant_id is None:
        return
    ctx_id = current_tenant_id()
    if ctx_id is None:
        return
    if payload_tenant_id != ctx_id:
        if tenant_flags.foundations_enabled():
            metrics.increment(metrics.SCOPE_VIOLATION)
        raise TenantScopeViolation('Payload tenant_id does not match request context')
