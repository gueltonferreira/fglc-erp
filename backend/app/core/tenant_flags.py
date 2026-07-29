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


# ── Global Identity flags (Phase 2.3) ───────────────────────────────────────

def global_identity_enabled() -> bool:
    return _flag('global_identity_enabled')


def global_identity_dual_read() -> bool:
    return global_identity_enabled() and _flag('global_identity_dual_read')


def global_identity_dual_write() -> bool:
    return global_identity_enabled() and _flag('global_identity_dual_write')


def global_identity_login_enabled() -> bool:
    return global_identity_enabled() and _flag('global_identity_login_enabled')


def legacy_user_fallback_enabled() -> bool:
    return _flag('legacy_user_fallback_enabled')


def require_active_membership() -> bool:
    return global_identity_enabled() and _flag('require_active_membership')


def allow_tenant_switching() -> bool:
    return global_identity_enabled() and _flag('allow_tenant_switching')
