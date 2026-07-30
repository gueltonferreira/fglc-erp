"""Platform domain layer — tenant-aware commercial abstractions (Phase 2.5)."""

from app.platform.domain.entity_registry import (
    ENTITY_SCOPE_REGISTRY,
    ScopeKind,
    get_scope_spec,
    list_scope_specs,
    scope_applier_for,
)
from app.platform.domain.guard import DomainTenantGuard
from app.platform.domain.query import TenantAwareQuery
from app.platform.domain.repository import TenantAwareRepository
from app.platform.domain.rbac import DomainTenantRBAC

__all__ = [
    "ENTITY_SCOPE_REGISTRY",
    "ScopeKind",
    "get_scope_spec",
    "list_scope_specs",
    "scope_applier_for",
    "DomainTenantGuard",
    "TenantAwareQuery",
    "TenantAwareRepository",
    "DomainTenantRBAC",
]
