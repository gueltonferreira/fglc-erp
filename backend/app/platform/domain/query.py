"""Tenant-aware query builder (Phase 2.5)."""

from __future__ import annotations

from uuid import UUID

from sqlalchemy import Select, select
from sqlalchemy.orm import DeclarativeBase

from app.platform.domain.entity_registry import get_scope_spec, scope_applier_for
from app.platform.tenancy.context import current_tenant_id, require_tenant_context
from app.platform.tenancy.scoping import apply_tenant_scope, model_is_tenant_scoped


class TenantAwareQuery:
    """Build SELECTs scoped to the active (or explicit) tenant.

    Uses direct ``tenant_id`` when present; otherwise applies join strategies
    from the entity registry — without requiring schema changes.
    """

    @staticmethod
    def resolve_tenant_id(tenant_id: UUID | None = None) -> UUID:
        if tenant_id is not None:
            return tenant_id
        tid = current_tenant_id()
        if tid is None:
            return require_tenant_context().tenant_id
        return tid

    @classmethod
    def select_entity(
        cls,
        model: type[DeclarativeBase],
        *,
        entity_type: str | None = None,
        tenant_id: UUID | None = None,
    ) -> Select:
        """``select(model)`` with tenant isolation applied when a strategy exists."""
        stmt: Select = select(model)
        return cls.apply(stmt, model=model, entity_type=entity_type, tenant_id=tenant_id)

    @classmethod
    def apply(
        cls,
        stmt: Select,
        *,
        model: type[DeclarativeBase] | None = None,
        entity_type: str | None = None,
        tenant_id: UUID | None = None,
    ) -> Select:
        tid = cls.resolve_tenant_id(tenant_id)

        if entity_type:
            applier = scope_applier_for(entity_type)
            if applier is not None:
                return applier(stmt, tid)

        if model is not None and model_is_tenant_scoped(model):
            return apply_tenant_scope(stmt, model, tenant_id=tid)

        return stmt

    @classmethod
    def strategy_kind(cls, entity_type: str) -> str | None:
        spec = get_scope_spec(entity_type)
        return None if spec is None else spec.kind.value
