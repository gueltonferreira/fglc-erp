"""Tenant Management foundation feature flags (Phase 2.1).

All flags are reversible via environment variables. Production keeps legacy
behaviour until explicitly opted in — see docs/zentra/tenant-management/implementation/.
"""

from __future__ import annotations

from app.core.config import settings


def _flag(name: str) -> bool:
    return bool(getattr(settings, name))


def foundations_enabled() -> bool:
    return _flag('tenant_foundations_enabled')


def enforcement_enabled() -> bool:
    return foundations_enabled() and _flag('tenant_enforcement')


def allow_default_tenant() -> bool:
    return _flag('allow_default_tenant')


def allow_legacy_fglc_auth() -> bool:
    return _flag('allow_legacy_fglc_auth')


def require_tenant_header() -> bool:
    return foundations_enabled() and _flag('require_tenant_header')


def require_tenant_claim_match() -> bool:
    return foundations_enabled() and _flag('require_tenant_claim_match')


def strict_mode() -> bool:
    return foundations_enabled() and _flag('tenant_strict_mode')


def should_block_on_conflict() -> bool:
    """Block spoofing conflicts when strict or claim-match enforcement is on."""
    return strict_mode() or require_tenant_claim_match() or enforcement_enabled()
