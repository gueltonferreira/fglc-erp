"""SQL helpers for tenant-scoped queries."""

from __future__ import annotations

from typing import TypeVar
from uuid import UUID

from sqlalchemy import Select
from sqlalchemy.orm import DeclarativeBase

from app.platform.tenancy.context import current_tenant_id, require_tenant_context

T = TypeVar('T', bound=DeclarativeBase)


def apply_tenant_filter(stmt: Select, model: type[T], tenant_id: UUID | None = None) -> Select:
    """Restrict a select to one tenant when the model has ``tenant_id``."""
    if not hasattr(model, 'tenant_id'):
        return stmt
    tid = tenant_id if tenant_id is not None else current_tenant_id()
    if tid is None:
        tid = require_tenant_context().tenant_id
    return stmt.where(model.tenant_id == tid)


def assert_same_tenant(entity_tenant_id: UUID, *, allow_missing_context: bool = False) -> None:
    ctx_id = current_tenant_id()
    if ctx_id is None:
        if allow_missing_context:
            return
        require_tenant_context()
        return
    if entity_tenant_id != ctx_id:
        raise PermissionError('Cross-tenant access denied')
