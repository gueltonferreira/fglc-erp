"""Tenant enforcement modes (Phase 2.4).

Modes (blueprint ``TENANT_ENFORCEMENT=off|soft|hard``):

- ``off``  — no enforcement from this flag (FGLC-compatible default)
- ``soft`` — log/metric on conflicts and scope mismatches; do not block
- ``hard`` — block conflicts with 401/403

Data isolation filters (``apply_tenant_scope``) remain available in all modes;
soft vs hard only controls whether spoofing/conflict *blocks* the request.
"""

from __future__ import annotations

import logging
from enum import StrEnum
from uuid import UUID

from app.core.config import settings
from app.platform.tenancy import metrics
from app.platform.tenancy.exceptions import TenantScopeViolation

logger = logging.getLogger(__name__)


class EnforcementMode(StrEnum):
    OFF = "off"
    SOFT = "soft"
    HARD = "hard"


def parse_enforcement_mode(value: object) -> EnforcementMode:
    """Parse env/settings value into an EnforcementMode.

    Backward compatibility:
    - bool False / ``0`` / ``false`` / ``no`` / ``off`` → OFF
    - bool True / ``1`` / ``true`` / ``yes`` → HARD (legacy foundations blocked)
    - ``soft`` → SOFT
    - ``hard`` → HARD
    """
    if isinstance(value, EnforcementMode):
        return value
    if isinstance(value, bool):
        return EnforcementMode.HARD if value else EnforcementMode.OFF
    if value is None:
        return EnforcementMode.OFF
    text = str(value).strip().lower()
    if text in {"", "0", "false", "no", "off"}:
        return EnforcementMode.OFF
    if text in {"soft"}:
        return EnforcementMode.SOFT
    if text in {"1", "true", "yes", "hard", "on"}:
        return EnforcementMode.HARD
    # Unknown values fail safe to OFF
    logger.warning("unknown_tenant_enforcement_mode", extra={"value": text})
    return EnforcementMode.OFF


def get_enforcement_mode() -> EnforcementMode:
    return parse_enforcement_mode(getattr(settings, "tenant_enforcement", EnforcementMode.OFF))


def is_enforcement_off() -> bool:
    return get_enforcement_mode() == EnforcementMode.OFF


def is_enforcement_soft() -> bool:
    return get_enforcement_mode() == EnforcementMode.SOFT


def is_enforcement_hard() -> bool:
    return get_enforcement_mode() == EnforcementMode.HARD


def enforcement_blocks_conflicts() -> bool:
    """True only in hard mode (soft logs without blocking)."""
    return is_enforcement_hard()


def record_scope_mismatch(
    *,
    entity_tenant_id: UUID,
    context_tenant_id: UUID | None,
    resource_type: str = "",
    resource_id: str = "",
    correlation_id: str = "",
) -> None:
    """Always record a scope mismatch for observability."""
    metrics.increment(metrics.SCOPE_VIOLATION)
    logger.warning(
        "tenant_scope_mismatch",
        extra={
            "entity_tenant_id": str(entity_tenant_id),
            "context_tenant_id": str(context_tenant_id) if context_tenant_id else None,
            "resource_type": resource_type,
            "resource_id": resource_id,
            "correlation_id": correlation_id,
            "enforcement_mode": get_enforcement_mode().value,
        },
    )


def enforce_tenant_match(
    entity_tenant_id: UUID,
    *,
    context_tenant_id: UUID | None,
    allow_missing_context: bool = False,
    resource_type: str = "",
    resource_id: str = "",
    correlation_id: str = "",
) -> None:
    """Validate entity belongs to active tenant.

    - Missing context: raise unless ``allow_missing_context``.
    - Mismatch + hard: raise TenantScopeViolation.
    - Mismatch + soft/off: log + metric; soft does not raise for isolation
      *conflicts during migration prep* only when ``raise_on_soft=False`` —
      by default soft still raises for NEW service isolation (deny by default
      for cross-tenant reads). Soft only relaxes *spoofing/resolution* blocks.
    """
    if context_tenant_id is None:
        if allow_missing_context:
            return
        raise TenantScopeViolation("No tenant context for scoped access")

    if entity_tenant_id == context_tenant_id:
        return

    from app.core import tenant_flags

    if tenant_flags.foundations_enabled():
        record_scope_mismatch(
            entity_tenant_id=entity_tenant_id,
            context_tenant_id=context_tenant_id,
            resource_type=resource_type,
            resource_id=resource_id,
            correlation_id=correlation_id,
        )
    # Cross-tenant data access is always denied — soft mode does not leak rows.
    raise TenantScopeViolation("Cross-tenant access denied")
