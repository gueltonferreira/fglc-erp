"""Tenant Management foundation feature flags (Phase 2.1–2.6).

All flags are reversible via environment variables. Production keeps legacy
behaviour until explicitly opted in — see docs/zentra/tenant-management/implementation/.
"""

from __future__ import annotations

from app.core.config import settings


def _flag(name: str) -> bool:
    return bool(getattr(settings, name))


def foundations_enabled() -> bool:
    return _flag('tenant_foundations_enabled')


def enforcement_mode() -> str:
    """Return ``off`` | ``soft`` | ``hard`` (Phase 2.4)."""
    from app.platform.tenancy.enforcement import get_enforcement_mode

    return get_enforcement_mode().value


def enforcement_enabled() -> bool:
    """True when enforcement is soft or hard (not off) and foundations are on."""
    if not foundations_enabled():
        return False
    return enforcement_mode() in {'soft', 'hard'}


def enforcement_soft() -> bool:
    return foundations_enabled() and enforcement_mode() == 'soft'


def enforcement_hard() -> bool:
    return foundations_enabled() and enforcement_mode() == 'hard'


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
    """Block spoofing conflicts when hard enforcement, strict, or claim-match is on.

    Soft enforcement logs conflicts but does **not** block (Phase 2.4).
    """
    return strict_mode() or require_tenant_claim_match() or enforcement_hard()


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


# ── Migration preparation flags (Phase 2.4) ─────────────────────────────────

def migration_prep_enabled() -> bool:
    """Dry-run inventory/association APIs. Never implies backfill."""
    return foundations_enabled() and _flag('migration_prep_enabled')


# ── Commercial tenancy readiness (Phase 2.6) ────────────────────────────────

def commercial_tenancy_readiness_enabled() -> bool:
    """Status/catalog APIs for commercial adapter readiness. Default off.

    Never implies backfill, commercial router wiring, or data mutation.
    """
    return foundations_enabled() and _flag('commercial_tenancy_readiness_enabled')


def commercial_tenancy_wiring_enabled() -> bool:
    """Whether commercial routers may invoke tenant adapters.

    Phase 2.6 keeps this permanently False — adapters exist for preparation
    and tests only. Phase 3+ may introduce a separate opt-in wire flag.
    """
    return False


# ── FGLC tenant activation (Phase 3.1) ──────────────────────────────────────

def fglc_tenant_activation_enabled() -> bool:
    """Master gate for FGLC platform activation APIs (never commercial backfill)."""
    return foundations_enabled() and _flag('fglc_tenant_activation_enabled')


def fglc_tenant_activation_mode() -> str:
    """Return ``dry_run`` | ``apply``."""
    mode = str(getattr(settings, 'fglc_tenant_activation_mode', 'dry_run') or 'dry_run').strip().lower()
    return 'apply' if mode == 'apply' else 'dry_run'


def fglc_identity_linking_enabled() -> bool:
    return fglc_tenant_activation_enabled() and _flag('fglc_identity_linking_enabled')


def fglc_membership_bootstrap_enabled() -> bool:
    return fglc_tenant_activation_enabled() and _flag('fglc_membership_bootstrap_enabled')


def fglc_subscription_bootstrap_enabled() -> bool:
    return fglc_tenant_activation_enabled() and _flag('fglc_subscription_bootstrap_enabled')


def fglc_activation_apply_allowed() -> bool:
    """Apply is blocked in production and requires explicit mode=apply + flags."""
    env = str(settings.app_env or '').strip().lower()
    if env in {'production', 'prod'}:
        return False
    return (
        fglc_tenant_activation_enabled()
        and fglc_tenant_activation_mode() == 'apply'
    )


# ── Commercial backfill dry-run (Phase 3.2) ─────────────────────────────────

def commercial_backfill_enabled() -> bool:
    """Master gate for commercial backfill dry-run APIs. Never implies apply."""
    return foundations_enabled() and _flag('commercial_backfill_enabled')


def commercial_backfill_mode() -> str:
    mode = str(getattr(settings, 'commercial_backfill_mode', 'dry_run') or 'dry_run').strip().lower()
    return 'apply' if mode == 'apply' else 'dry_run'


def commercial_backfill_allow_apply() -> bool:
    """Production Apply unlock — default False; set COMMERCIAL_BACKFILL_ALLOW_APPLY=true in window."""
    return bool(getattr(settings, 'commercial_backfill_allow_apply', False))


def controlled_apply_live_enabled() -> bool:
    """Same unlock as allow_apply — single official runtime gate (no alternate path)."""
    return commercial_backfill_allow_apply()


def commercial_backfill_backup_certified() -> bool:
    return bool(getattr(settings, 'commercial_backfill_backup_certified', False))


def commercial_backfill_staging_window_approved() -> bool:
    return bool(getattr(settings, 'commercial_backfill_staging_window_approved', False))


def commercial_backfill_strict_validation() -> bool:
    return bool(getattr(settings, 'commercial_backfill_strict_validation', True))


def commercial_backfill_batch_size() -> int:
    try:
        n = int(getattr(settings, 'commercial_backfill_batch_size', 500) or 500)
    except (TypeError, ValueError):
        n = 500
    return max(1, min(n, 5000))
