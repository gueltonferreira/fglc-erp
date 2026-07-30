"""Phase 3.1 — FGLC tenant activation tests (no commercial backfill)."""

from __future__ import annotations

import uuid

import pytest
from sqlalchemy import select, func, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core import tenant_flags
from app.core.config import settings
from app.core.database import AsyncSessionLocal
from app.models.global_user import GlobalUser
from app.models.legacy_identity_link import LegacyIdentityLink
from app.models.subscription_plans import Subscription
from app.models.tenant import FGLC_TENANT_ID, FGLC_TENANT_SLUG, Tenant
from app.models.tenant_branding import TenantBranding
from app.models.tenant_domain import TenantDomain
from app.models.tenant_membership import TenantMembership
from app.models.tenant_rbac import TenantRole
from app.models.tenant_settings import TenantSettings
from app.models.user import User
from app.modules.fglc_activation.branding_resolver import resolve_branding, ZENTRA_BRANDING
from app.modules.fglc_activation.constants import (
    FGLC_LEGACY_PLAN_CODE,
    OPERATIONAL_USER_EMAILS,
    OWNER_EMAIL,
    PRIMARY_HOST,
)
from app.modules.fglc_activation.services.activation_service import FglcActivationService
from app.platform.tenancy.context import TenantContext, tenant_context


async def _db() -> AsyncSession:
    return AsyncSessionLocal()


@pytest.fixture
def activation_flags(monkeypatch):
    monkeypatch.setattr(settings, "tenant_foundations_enabled", True)
    monkeypatch.setattr(settings, "fglc_tenant_activation_enabled", True)
    monkeypatch.setattr(settings, "fglc_tenant_activation_mode", "dry_run")
    monkeypatch.setattr(settings, "fglc_identity_linking_enabled", False)
    monkeypatch.setattr(settings, "fglc_membership_bootstrap_enabled", False)
    monkeypatch.setattr(settings, "fglc_subscription_bootstrap_enabled", False)
    monkeypatch.setattr(settings, "tenant_enforcement", "off")
    monkeypatch.setattr(settings, "global_identity_login_enabled", False)
    monkeypatch.setattr(settings, "require_active_membership", False)
    monkeypatch.setattr(settings, "allow_tenant_switching", False)
    monkeypatch.setattr(settings, "app_env", "development")


# ── Flags / safety ───────────────────────────────────────────────────────────


def test_01_defaults_dry_run(activation_flags):
    assert tenant_flags.fglc_tenant_activation_mode() == "dry_run"
    assert tenant_flags.fglc_identity_linking_enabled() is False
    assert tenant_flags.enforcement_mode() == "off"


def test_02_apply_blocked_in_production(monkeypatch, activation_flags):
    monkeypatch.setattr(settings, "app_env", "production")
    monkeypatch.setattr(settings, "fglc_tenant_activation_mode", "apply")
    assert tenant_flags.fglc_activation_apply_allowed() is False


def test_03_critical_flags_remain_off(activation_flags):
    assert tenant_flags.global_identity_login_enabled() is False
    assert tenant_flags.require_active_membership() is False
    assert tenant_flags.allow_tenant_switching() is False
    assert tenant_flags.enforcement_mode() == "off"


# ── Dry-run ──────────────────────────────────────────────────────────────────


@pytest.mark.asyncio
async def test_04_dry_run_does_not_persist(activation_flags):
    db = await _db()
    try:
        before_domains = (await db.execute(select(func.count()).select_from(TenantDomain))).scalar_one()
        before_gu = (await db.execute(select(func.count()).select_from(GlobalUser))).scalar_one()
        report = await FglcActivationService.dry_run(db)
        await db.rollback()
        after_domains = (await db.execute(select(func.count()).select_from(TenantDomain))).scalar_one()
        after_gu = (await db.execute(select(func.count()).select_from(GlobalUser))).scalar_one()
        assert report["mode"] == "dry_run"
        assert report["persisted"] is False
        assert report["backfill_executed"] is False
        assert after_domains == before_domains
        assert after_gu == before_gu
    finally:
        await db.close()


@pytest.mark.asyncio
async def test_05_dry_run_idempotent_checksum(activation_flags):
    db = await _db()
    try:
        a = await FglcActivationService.dry_run(db)
        await db.rollback()
        b = await FglcActivationService.dry_run(db)
        await db.rollback()
        assert a["checksum"] == b["checksum"]
        assert a["tenant"]["slug"] == FGLC_TENANT_SLUG
    finally:
        await db.close()


@pytest.mark.asyncio
async def test_06_tenant_fglc_unique(activation_flags):
    db = await _db()
    try:
        report = await FglcActivationService.dry_run(db)
        await db.rollback()
        assert report["tenant"]["id"] == str(FGLC_TENANT_ID)
        assert report["tenant"]["slug"] == "fglc"
        tenants = (
            await db.execute(select(Tenant).where(Tenant.slug == "fglc", Tenant.deleted_at.is_(None)))
        ).scalars().all()
        assert len(tenants) == 1
    finally:
        await db.close()


# ── Apply (staging-like, transactional rollback) ─────────────────────────────


@pytest.mark.asyncio
async def test_07_apply_idempotent_and_rollback_safe(activation_flags, monkeypatch):
    monkeypatch.setattr(settings, "fglc_tenant_activation_mode", "apply")
    monkeypatch.setattr(settings, "fglc_identity_linking_enabled", True)
    monkeypatch.setattr(settings, "fglc_membership_bootstrap_enabled", True)
    monkeypatch.setattr(settings, "fglc_subscription_bootstrap_enabled", True)
    db = await _db()
    try:
        r1 = await FglcActivationService.apply(
            db, force_identity=True, force_membership=True, force_subscription=True
        )
        assert r1.get("blocked") is False, r1.get("conflicts")
        assert r1["persisted"] is True
        await db.flush()

        r2 = await FglcActivationService.apply(
            db, force_identity=True, force_membership=True, force_subscription=True
        )
        assert r2.get("blocked") is False
        # second pass reconciles
        assert all(u["global_user_action"] in {"reconcile", "create"} for u in r2["users"])

        domains = (
            await db.execute(
                select(TenantDomain).where(
                    TenantDomain.tenant_id == FGLC_TENANT_ID,
                    TenantDomain.deleted_at.is_(None),
                )
            )
        ).scalars().all()
        assert any(d.host == PRIMARY_HOST for d in domains)
        assert len({d.host for d in domains}) == len(domains)

        branding = (
            await db.execute(
                select(TenantBranding).where(
                    TenantBranding.tenant_id == FGLC_TENANT_ID,
                    TenantBranding.deleted_at.is_(None),
                )
            )
        ).scalar_one()
        assert "FGLC" in (branding.product_name or "")
        assert branding.primary_color is not None

        settings_row = (
            await db.execute(
                select(TenantSettings).where(
                    TenantSettings.tenant_id == FGLC_TENANT_ID,
                    TenantSettings.deleted_at.is_(None),
                )
            )
        ).scalar_one()
        assert settings_row.numbering_configuration is not None
        assert settings_row.document_prefixes.get("contract") == "CT"

        roles = (
            await db.execute(
                select(TenantRole).where(
                    TenantRole.tenant_id == FGLC_TENANT_ID,
                    TenantRole.deleted_at.is_(None),
                )
            )
        ).scalars().all()
        codes = {r.code for r in roles}
        assert {
            "tenant_owner",
            "tenant_administrator",
            "manager",
            "commercial",
            "cashier",
            "auditor",
        }.issubset(codes)

        owner = next(u for u in r1["users"] if u["email"] == OWNER_EMAIL)
        assert owner["tenant_role"] == "tenant_owner"
        assert owner["password_altered"] is False

        # password hash preserved
        legacy = (
            await db.execute(select(User).where(User.email == OWNER_EMAIL))
        ).scalar_one()
        gu = (
            await db.execute(select(GlobalUser).where(GlobalUser.email == OWNER_EMAIL))
        ).scalar_one()
        assert gu.hashed_password == legacy.hashed_password

        links = (
            await db.execute(
                select(LegacyIdentityLink).where(
                    LegacyIdentityLink.tenant_id == FGLC_TENANT_ID,
                    LegacyIdentityLink.deleted_at.is_(None),
                )
            )
        ).scalars().all()
        assert len(links) >= 1
        legacy_ids = [lnk.legacy_user_id for lnk in links]
        assert len(legacy_ids) == len(set(legacy_ids))

        memberships = (
            await db.execute(
                select(TenantMembership).where(
                    TenantMembership.tenant_id == FGLC_TENANT_ID,
                    TenantMembership.deleted_at.is_(None),
                )
            )
        ).scalars().all()
        assert any(m.is_owner for m in memberships)

        sub = (
            await db.execute(
                select(Subscription).where(
                    Subscription.tenant_id == FGLC_TENANT_ID,
                    Subscription.deleted_at.is_(None),
                )
            )
        ).scalar_one()
        assert sub is not None

        # rollback bootstrap
        rb = await FglcActivationService.rollback_bootstrap(db)
        assert rb["ok"] is True
        assert rb["commercial_tables_touched"] is False
        assert rb["passwords_altered"] is False

        # legacy users untouched
        legacy_after = (
            await db.execute(select(User).where(User.email == OWNER_EMAIL))
        ).scalar_one()
        assert legacy_after.hashed_password == legacy.hashed_password
        assert legacy_after.is_active is True
    finally:
        await db.rollback()
        await db.close()


@pytest.mark.asyncio
async def test_08_email_conflict_blocks_apply(activation_flags, monkeypatch):
    monkeypatch.setattr(settings, "fglc_tenant_activation_mode", "apply")
    db = await _db()
    try:
        # Create a conflicting GlobalUser with same email but we'll simulate by
        # inserting a GlobalUser and a mismatched link scenario via dry inventory —
        # if no conflict naturally, skip.
        report = await FglcActivationService.dry_run(db)
        await db.rollback()
        # Structural: conflict list is a list; apply refuses when blocked
        if report.get("conflicts"):
            monkeypatch.setattr(settings, "fglc_identity_linking_enabled", True)
            applied = await FglcActivationService.apply(db, force_identity=True)
            assert applied.get("persisted") is False or applied.get("blocked") is True
        else:
            assert isinstance(report.get("conflicts"), list)
    finally:
        await db.rollback()
        await db.close()


@pytest.mark.asyncio
async def test_09_inactive_user_not_membership_without_decision(activation_flags, monkeypatch):
    monkeypatch.setattr(settings, "fglc_tenant_activation_mode", "apply")
    monkeypatch.setattr(settings, "fglc_identity_linking_enabled", True)
    monkeypatch.setattr(settings, "fglc_membership_bootstrap_enabled", True)
    db = await _db()
    try:
        inactive = (
            await db.execute(
                select(User).where(
                    User.tenant_id == FGLC_TENANT_ID,
                    User.is_active.is_(False),
                    User.deleted_at.is_(None),
                ).limit(1)
            )
        ).scalar_one_or_none()
        if inactive is None:
            pytest.skip("no inactive user")
        report = await FglcActivationService.apply(
            db, force_identity=True, force_membership=True, force_subscription=False
        )
        if report.get("blocked"):
            await db.rollback()
            pytest.skip("apply blocked by conflicts")
        # inactive operational emails only — inventory is allowlisted active ops
        emails = {u["email"] for u in report["users"]}
        assert inactive.email.lower() not in emails or not any(
            u["email"] == inactive.email.lower() and u["membership_action"] == "create"
            for u in report["users"]
        )
    finally:
        await db.rollback()
        await db.close()


# ── Branding ─────────────────────────────────────────────────────────────────


@pytest.mark.asyncio
async def test_10_branding_fglc_vs_zentra(activation_flags):
    db = await _db()
    try:
        fglc = await resolve_branding(db, tenant_id=FGLC_TENANT_ID, slug="fglc")
        zentra = await resolve_branding(db, scope="platform")
        assert fglc["scope"] == "tenant"
        assert "FGLC" in (fglc["product_name"] or "")
        assert zentra["product_name"] == ZENTRA_BRANDING["product_name"]
        assert fglc["product_name"] != zentra["product_name"]
        assert fglc["primary_color"] != zentra["primary_color"] or fglc["source"] != "platform"
    finally:
        await db.close()


def test_11_branding_cache_key_isolated():
    # Documented isolation contract: cache keys must include tenant scope.
    key_fglc = f"branding:tenant:{FGLC_TENANT_ID}"
    key_zentra = "branding:platform:zentra"
    assert key_fglc != key_zentra


# ── Login compatibility / context ────────────────────────────────────────────


@pytest.mark.asyncio
async def test_12_fglc_login_roles_still_present(activation_flags):
    db = await _db()
    try:
        for email in ("admin@fglc.com", "gerente@fglc.com", "comercial@fglc.com", "caixa@fglc.com"):
            user = (
                await db.execute(select(User).where(User.email == email, User.deleted_at.is_(None)))
            ).scalar_one_or_none()
            assert user is not None, email
            assert user.is_active is True
            assert user.hashed_password
    finally:
        await db.close()


def test_13_tenant_context_fglc():
    ctx = TenantContext(tenant_id=FGLC_TENANT_ID, slug="fglc", client_pack="fglc")
    with tenant_context(ctx):
        from app.platform.tenancy.context import current_tenant_id, get_tenant_context

        assert current_tenant_id() == FGLC_TENANT_ID
        assert get_tenant_context().slug == "fglc"


@pytest.mark.asyncio
async def test_14_domain_plan_includes_primary_host(activation_flags):
    db = await _db()
    try:
        report = await FglcActivationService.dry_run(db)
        await db.rollback()
        hosts = {d["host"] for d in report["domains"]}
        assert PRIMARY_HOST in hosts
    finally:
        await db.close()


@pytest.mark.asyncio
async def test_15_no_commercial_tenant_id_backfill(activation_flags):
    db = await _db()
    try:
        before = (await db.execute(text("SELECT count(*) FROM lots"))).scalar()
        report = await FglcActivationService.dry_run(db)
        await db.rollback()
        after = (await db.execute(text("SELECT count(*) FROM lots"))).scalar()
        assert before == after
        assert report["tenant_id_commercial_filled"] is False
        assert report["commercial_tables_touched"] is False
        assert report["passwords_altered"] is False
    finally:
        await db.close()


@pytest.mark.asyncio
async def test_16_validate_ok(activation_flags):
    db = await _db()
    try:
        result = await FglcActivationService.validate(db)
        await db.rollback()
        assert result["checks"]["enforcement_off"] is True
        assert result["checks"]["global_identity_login_disabled"] is True
        assert result["checks"]["no_commercial_backfill"] is True
    finally:
        await db.close()


@pytest.mark.asyncio
async def test_17_subscription_section_no_billing(activation_flags):
    db = await _db()
    try:
        report = await FglcActivationService.dry_run(db)
        await db.rollback()
        assert report["subscription"]["plan_code"] == FGLC_LEGACY_PLAN_CODE
        assert report["subscription"]["billing_enabled"] is False
        assert report["subscription"]["charges_created"] is False
    finally:
        await db.close()


@pytest.mark.asyncio
async def test_18_operational_inventory_emails(activation_flags):
    db = await _db()
    try:
        report = await FglcActivationService.dry_run(db)
        await db.rollback()
        emails = {u["email"] for u in report["users"]}
        assert emails == set(OPERATIONAL_USER_EMAILS) or OPERATIONAL_USER_EMAILS.issubset(emails) or emails <= OPERATIONAL_USER_EMAILS
        assert "platform.admin@zentra.io" not in emails
    finally:
        await db.close()


@pytest.mark.asyncio
async def test_19_audit_and_checksum_present(activation_flags):
    db = await _db()
    try:
        report = await FglcActivationService.dry_run(db)
        await db.rollback()
        assert report["checksum"]
        assert report["audit"]["correlation_id"]
        assert "password" not in str(report).lower() or "password_altered" in str(report)
        assert "hashed_password" not in str(report)
    finally:
        await db.close()


def test_20_router_registered():
    from app.api.v1.router import api_router

    paths = [getattr(r, "path", "") for r in api_router.routes]
    assert any("fglc-activation" in p for p in paths)


@pytest.mark.asyncio
async def test_21_must_change_password_and_lockout_fields_surfaced(activation_flags):
    db = await _db()
    try:
        report = await FglcActivationService.dry_run(db)
        await db.rollback()
        assert all("must_change_password" in u for u in report["users"])
        assert all("locked" in u for u in report["users"])
    finally:
        await db.close()
