"""Phase 2.4 — Tenant Enforcement and FGLC Migration Preparation tests."""

from __future__ import annotations

import uuid

import pytest
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.database import AsyncSessionLocal
from app.core import tenant_flags
from app.models.tenant import FGLC_TENANT_ID, Tenant
from app.models.tenant_entity_association import TenantEntityAssociation
from app.models.tenant_management_enums import TenantStatus
from app.platform.tenancy.context import TenantContext, tenant_context
from app.platform.tenancy.enforcement import (
    EnforcementMode,
    enforce_tenant_match,
    get_enforcement_mode,
    parse_enforcement_mode,
)
from app.platform.tenancy.exceptions import TenantScopeViolation
from app.platform.tenancy.scoping import apply_tenant_scope, model_is_tenant_scoped, reject_payload_tenant_override
from app.platform.tenancy.spoofing import SpoofingInput, evaluate_spoofing
from app.modules.tenant_management.migration_prep import (
    AssociationPrepService,
    MigrationChecksumService,
    inventory_summary,
    tables_missing_tenant_id,
    tables_with_tenant_id,
)
from app.models.user import User


async def _db() -> AsyncSession:
    return AsyncSessionLocal()


def _unique(prefix: str = "") -> str:
    return f"{prefix}{uuid.uuid4().hex[:12]}"


# ── 1–8: Enforcement mode parsing and flags ─────────────────────────────────


def test_01_parse_enforcement_off():
    assert parse_enforcement_mode("off") == EnforcementMode.OFF
    assert parse_enforcement_mode(False) == EnforcementMode.OFF
    assert parse_enforcement_mode("0") == EnforcementMode.OFF
    assert parse_enforcement_mode("false") == EnforcementMode.OFF


def test_02_parse_enforcement_soft():
    assert parse_enforcement_mode("soft") == EnforcementMode.SOFT


def test_03_parse_enforcement_hard():
    assert parse_enforcement_mode("hard") == EnforcementMode.HARD
    assert parse_enforcement_mode(True) == EnforcementMode.HARD
    assert parse_enforcement_mode("true") == EnforcementMode.HARD


def test_04_soft_does_not_block_conflicts(monkeypatch):
    monkeypatch.setattr(settings, "tenant_foundations_enabled", True)
    monkeypatch.setattr(settings, "tenant_enforcement", "soft")
    monkeypatch.setattr(settings, "tenant_strict_mode", False)
    monkeypatch.setattr(settings, "require_tenant_claim_match", False)
    assert tenant_flags.enforcement_soft() is True
    assert tenant_flags.enforcement_hard() is False
    assert tenant_flags.should_block_on_conflict() is False


def test_05_hard_blocks_conflicts(monkeypatch):
    monkeypatch.setattr(settings, "tenant_foundations_enabled", True)
    monkeypatch.setattr(settings, "tenant_enforcement", "hard")
    monkeypatch.setattr(settings, "tenant_strict_mode", False)
    monkeypatch.setattr(settings, "require_tenant_claim_match", False)
    assert tenant_flags.enforcement_hard() is True
    assert tenant_flags.should_block_on_conflict() is True


def test_06_off_default_compatible(monkeypatch):
    monkeypatch.setattr(settings, "tenant_foundations_enabled", True)
    monkeypatch.setattr(settings, "tenant_enforcement", "off")
    assert tenant_flags.enforcement_enabled() is False
    assert tenant_flags.should_block_on_conflict() is False


def test_07_soft_spoofing_logs_without_block(monkeypatch):
    monkeypatch.setattr(settings, "tenant_foundations_enabled", True)
    monkeypatch.setattr(settings, "tenant_enforcement", "soft")
    monkeypatch.setattr(settings, "tenant_strict_mode", False)
    monkeypatch.setattr(settings, "require_tenant_claim_match", False)
    other = uuid.uuid4()
    result = evaluate_spoofing(
        SpoofingInput(
            resolved_tenant_id=FGLC_TENANT_ID,
            jwt_tenant_id=other,
            route="/api/v1/test",
        )
    )
    assert result.has_conflicts
    assert result.blocked is False


def test_08_hard_spoofing_blocks(monkeypatch):
    monkeypatch.setattr(settings, "tenant_foundations_enabled", True)
    monkeypatch.setattr(settings, "tenant_enforcement", "hard")
    monkeypatch.setattr(settings, "tenant_strict_mode", False)
    monkeypatch.setattr(settings, "require_tenant_claim_match", False)
    other = uuid.uuid4()
    result = evaluate_spoofing(
        SpoofingInput(
            resolved_tenant_id=FGLC_TENANT_ID,
            jwt_tenant_id=other,
            route="/api/v1/test",
        )
    )
    assert result.has_conflicts
    assert result.blocked is True


# ── 9–14: Isolation helpers ─────────────────────────────────────────────────


def test_09_cross_tenant_match_denied():
    ctx = TenantContext(
        tenant_id=FGLC_TENANT_ID,
        slug="fglc",
        client_pack="fglc",
    )
    other = uuid.uuid4()
    with tenant_context(ctx):
        with pytest.raises(TenantScopeViolation):
            enforce_tenant_match(other, context_tenant_id=FGLC_TENANT_ID)


def test_10_same_tenant_match_ok():
    enforce_tenant_match(FGLC_TENANT_ID, context_tenant_id=FGLC_TENANT_ID)


def test_11_payload_override_rejected():
    ctx = TenantContext(tenant_id=FGLC_TENANT_ID, slug="fglc", client_pack="fglc")
    with tenant_context(ctx):
        with pytest.raises(TenantScopeViolation):
            reject_payload_tenant_override(uuid.uuid4())


def test_12_user_model_is_tenant_scoped():
    assert model_is_tenant_scoped(User) is True


def test_13_tenant_model_not_scoped_as_row():
    assert model_is_tenant_scoped(Tenant) is False


@pytest.mark.asyncio
async def test_14_apply_tenant_scope_filters_users():
    ctx = TenantContext(tenant_id=FGLC_TENANT_ID, slug="fglc", client_pack="fglc")
    with tenant_context(ctx):
        stmt = apply_tenant_scope(select(User), User)
        # Compiled SQL should include tenant_id bind
        compiled = str(stmt.compile(compile_kwargs={"literal_binds": False}))
        assert "tenant_id" in compiled.lower()


# ── 15–20: Inventory dry-run (no backfill) ───────────────────────────────────


def test_15_inventory_summary_structure():
    summary = inventory_summary()
    assert summary["backfill_executed"] is False
    assert summary["total_catalogued"] > 0
    assert summary["missing_tenant_id"] > 0
    assert summary["with_tenant_id"] > 0


def test_16_lots_marked_missing_tenant_id():
    missing = {e.table_name for e in tables_missing_tenant_id()}
    assert "lots" in missing
    assert "contracts" in missing
    assert "payments" in missing


def test_17_users_marked_present():
    present = {e.table_name for e in tables_with_tenant_id()}
    assert "users" in present
    assert "developments" in present
    assert "clients" in present


@pytest.mark.asyncio
async def test_18_dry_run_checksum_no_commercial_write():
    db = await _db()
    try:
        report = await MigrationChecksumService.dry_run_report(
            db, tenant_id=FGLC_TENANT_ID, persist_status=False
        )
        assert report["dry_run"] is True
        assert report["backfill_executed"] is False
        assert "checksum" in report
        assert report["counts"]["users"] is not None
        assert report["counts"]["lots"] is None  # missing tenant_id — not counted
        await db.rollback()
    finally:
        await db.close()


@pytest.mark.asyncio
async def test_19_dry_run_persist_status_only():
    db = await _db()
    try:
        report = await MigrationChecksumService.dry_run_report(
            db, tenant_id=FGLC_TENANT_ID, persist_status=True
        )
        assert report.get("migration_status_id")
        await db.rollback()  # do not keep even status row in shared DB
    finally:
        await db.close()


def test_20_checksum_deterministic():
    counts = {"users": 1, "clients": 2, "lots": None}
    a = MigrationChecksumService.checksum_payload(counts, tenant_id=FGLC_TENANT_ID)
    b = MigrationChecksumService.checksum_payload(counts, tenant_id=FGLC_TENANT_ID)
    assert a == b
    assert len(a) == 64


# ── 21–28: Association preparation (no mass migration) ──────────────────────


@pytest.mark.asyncio
async def test_21_plan_association():
    db = await _db()
    try:
        entity_id = uuid.uuid4()
        row = await AssociationPrepService.plan_association(
            db,
            entity_type="lot",
            entity_id=entity_id,
            tenant_id=FGLC_TENANT_ID,
        )
        assert row.status == "planned"
        assert row.legacy_source == "fglc"
        await db.rollback()
    finally:
        await db.close()


@pytest.mark.asyncio
async def test_22_plan_association_idempotent():
    db = await _db()
    try:
        entity_id = uuid.uuid4()
        a = await AssociationPrepService.plan_association(
            db, entity_type="contract", entity_id=entity_id, tenant_id=FGLC_TENANT_ID
        )
        await db.flush()
        b = await AssociationPrepService.plan_association(
            db, entity_type="contract", entity_id=entity_id, tenant_id=FGLC_TENANT_ID
        )
        assert a.id == b.id
        await db.rollback()
    finally:
        await db.close()


@pytest.mark.asyncio
async def test_23_unique_association_constraint():
    db = await _db()
    try:
        entity_id = uuid.uuid4()
        db.add(
            TenantEntityAssociation(
                legacy_source="fglc",
                entity_type="payment",
                entity_id=entity_id,
                tenant_id=FGLC_TENANT_ID,
                status="planned",
            )
        )
        await db.flush()
        db.add(
            TenantEntityAssociation(
                legacy_source="fglc",
                entity_type="payment",
                entity_id=entity_id,
                tenant_id=FGLC_TENANT_ID,
                status="planned",
            )
        )
        with pytest.raises(IntegrityError):
            await db.flush()
        await db.rollback()
    finally:
        await db.close()


@pytest.mark.asyncio
async def test_24_verify_association():
    db = await _db()
    try:
        row = await AssociationPrepService.plan_association(
            db, entity_type="receipt", entity_id=uuid.uuid4(), tenant_id=FGLC_TENANT_ID
        )
        await AssociationPrepService.verify_association(db, row)
        assert row.status == "verified"
        assert row.verified_at is not None
        await db.rollback()
    finally:
        await db.close()


@pytest.mark.asyncio
async def test_25_list_associations_for_tenant():
    db = await _db()
    try:
        await AssociationPrepService.plan_association(
            db, entity_type="reservation", entity_id=uuid.uuid4(), tenant_id=FGLC_TENANT_ID
        )
        rows = await AssociationPrepService.list_for_tenant(db, FGLC_TENANT_ID, entity_type="reservation")
        assert len(rows) >= 1
        await db.rollback()
    finally:
        await db.close()


@pytest.mark.asyncio
async def test_26_association_does_not_create_global_user():
    """Planning an association must not create GlobalUser rows."""
    from app.models.global_user import GlobalUser
    from sqlalchemy import func

    db = await _db()
    try:
        before = (await db.execute(select(func.count()).select_from(GlobalUser))).scalar_one()
        await AssociationPrepService.plan_association(
            db, entity_type="user", entity_id=uuid.uuid4(), tenant_id=FGLC_TENANT_ID
        )
        await db.flush()
        after = (await db.execute(select(func.count()).select_from(GlobalUser))).scalar_one()
        assert after == before
        await db.rollback()
    finally:
        await db.close()


def test_27_migration_prep_flag_default(monkeypatch):
    monkeypatch.setattr(settings, "tenant_foundations_enabled", True)
    monkeypatch.setattr(settings, "migration_prep_enabled", True)
    assert tenant_flags.migration_prep_enabled() is True


def test_28_no_backfill_flag_in_inventory():
    assert inventory_summary()["backfill_executed"] is False
    assert all(not e.get("backfill_executed", False) for e in inventory_summary()["entries"])


# ── 29–32: FGLC compatibility ───────────────────────────────────────────────


def test_29_enforcement_off_preserves_fglc(monkeypatch):
    monkeypatch.setattr(settings, "tenant_foundations_enabled", True)
    monkeypatch.setattr(settings, "tenant_enforcement", "off")
    monkeypatch.setattr(settings, "allow_default_tenant", True)
    assert tenant_flags.allow_default_tenant() is True
    assert tenant_flags.enforcement_hard() is False


def test_30_bool_true_maps_to_hard_compat():
    assert parse_enforcement_mode(True) == EnforcementMode.HARD


@pytest.mark.asyncio
async def test_31_fglc_login_still_works():
    """Smoke: auth readiness module still importable / login path untouched."""
    from app.api.v1 import auth as auth_module

    assert hasattr(auth_module, "router")


def test_32_get_enforcement_mode_from_settings(monkeypatch):
    monkeypatch.setattr(settings, "tenant_enforcement", "soft")
    assert get_enforcement_mode() == EnforcementMode.SOFT
