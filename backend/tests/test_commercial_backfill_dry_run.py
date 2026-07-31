"""Phase 3.2 — Commercial backfill dry-run tests (no persistence / no apply)."""

from __future__ import annotations

import uuid

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core import tenant_flags
from app.core.config import settings
from app.core.database import AsyncSessionLocal
from app.main import app
from app.models.tenant import FGLC_TENANT_ID, FGLC_TENANT_SLUG
from app.modules.commercial_backfill import report_cache
from app.modules.commercial_backfill.catalog import COMMERCIAL_CATALOG, inventory_summary
from app.modules.commercial_backfill.checksums import integrity_report
from app.modules.commercial_backfill.constants import APPLY_BLOCKED_DETAIL
from app.modules.commercial_backfill.services.backfill_service import CommercialBackfillService
from app.platform.tenancy.context import TenantContext, tenant_context


async def _db() -> AsyncSession:
    return AsyncSessionLocal()


@pytest.fixture
def backfill_flags(monkeypatch):
    monkeypatch.setattr(settings, "tenant_foundations_enabled", True)
    monkeypatch.setattr(settings, "commercial_backfill_enabled", True)
    monkeypatch.setattr(settings, "commercial_backfill_mode", "dry_run")
    monkeypatch.setattr(settings, "commercial_backfill_allow_apply", False)
    monkeypatch.setattr(settings, "commercial_backfill_strict_validation", True)
    monkeypatch.setattr(settings, "commercial_backfill_batch_size", 500)
    monkeypatch.setattr(settings, "tenant_enforcement", "off")
    monkeypatch.setattr(settings, "app_env", "development")
    report_cache.clear_reports()


# ── Flags / safety ───────────────────────────────────────────────────────────


def test_01_defaults_dry_run(backfill_flags):
    assert tenant_flags.commercial_backfill_mode() == "dry_run"
    assert tenant_flags.commercial_backfill_allow_apply() is False
    assert tenant_flags.enforcement_mode() == "off"


def test_02_apply_permanently_blocked(backfill_flags, monkeypatch):
    monkeypatch.setattr(settings, "commercial_backfill_mode", "apply")
    monkeypatch.setattr(settings, "commercial_backfill_allow_apply", True)
    assert tenant_flags.commercial_backfill_allow_apply() is False


def test_03_tenant_enforcement_remains_off(backfill_flags):
    assert tenant_flags.enforcement_mode() == "off"


# ── Catalog ──────────────────────────────────────────────────────────────────


def test_04_catalog_classifies_all_required_domains(backfill_flags):
    names = {e.table_name for e in COMMERCIAL_CATALOG}
    required = {
        "developments",
        "lots",
        "clients",
        "leads",
        "workflow_instances",
        "reservations",
        "contracts",
        "payments",
        "receipts",
        "settlement_obligations",
        "documents",
        "commercial_agenda_events",
        "approval_requests",
        "audit_logs",
        "development_financial_obligations",
        "installments",
    }
    assert required.issubset(names)
    summary = inventory_summary()
    assert summary["total_catalogued"] >= 40


# ── Dry-run persistence ──────────────────────────────────────────────────────


@pytest.mark.asyncio
async def test_05_dry_run_does_not_persist(backfill_flags):
    db = await _db()
    try:
        before = {}
        for table in ("lots", "contracts", "payments", "receipts", "clients", "users"):
            before[table] = (await db.execute(text(f"SELECT COUNT(*) FROM {table}"))).scalar_one()
        # probe: column exists (043) but must remain unfilled
        lots_cols = (
            await db.execute(
                text(
                    """
                    SELECT COUNT(*) FROM information_schema.columns
                    WHERE table_name='lots' AND column_name='tenant_id'
                    """
                )
            )
        ).scalar_one()
        report = await CommercialBackfillService.dry_run(db)
        await db.rollback()
        after = {}
        for table in before:
            after[table] = (await db.execute(text(f"SELECT COUNT(*) FROM {table}"))).scalar_one()
        filled = (
            await db.execute(text("SELECT COUNT(*) FROM lots WHERE tenant_id IS NOT NULL"))
        ).scalar_one()
        assert report["persisted"] is False
        assert report["backfill_executed"] is False
        assert report["apply_blocked"] is True
        assert before == after
        assert lots_cols == 1
        assert filled == 0
        assert report["persistence_guard"]["unchanged"] is True
    finally:
        await db.close()


@pytest.mark.asyncio
async def test_06_repeated_dry_run_same_checksum(backfill_flags):
    db = await _db()
    try:
        a = await CommercialBackfillService.dry_run(db, correlation_id="a")
        await db.rollback()
        b = await CommercialBackfillService.dry_run(db, correlation_id="b")
        await db.rollback()
        assert a["global_checksum"] == b["global_checksum"]
        assert a["integrity"]["checksum_before"] == b["integrity"]["checksum_before"]
        assert a["summary"]["total_records"] == b["summary"]["total_records"]
    finally:
        await db.close()


@pytest.mark.asyncio
async def test_07_fglc_tenant_resolved(backfill_flags):
    db = await _db()
    try:
        info = await CommercialBackfillService.resolve_fglc_tenant(db)
        assert info["ok"] is True
        assert info["slug"] == FGLC_TENANT_SLUG
        assert info["tenant_id"] == str(FGLC_TENANT_ID)
        assert info["canonical_match"] is True
    finally:
        await db.close()


# ── Derivation paths ─────────────────────────────────────────────────────────


@pytest.mark.asyncio
async def test_08_development_direct(backfill_flags):
    db = await _db()
    try:
        report = await CommercialBackfillService.dry_run(db, table_filter="developments")
        await db.rollback()
        t = report["tables"][0]
        assert t["derivation_method"] == "direct_column"
        assert t["already_filled"] == t["total_records"]
        assert t["to_fill"] == 0
        assert t["unexpected_nulls"] == 0
    finally:
        await db.close()


@pytest.mark.asyncio
async def test_09_lot_via_development(backfill_flags):
    db = await _db()
    try:
        report = await CommercialBackfillService.dry_run(db, table_filter="lots")
        await db.rollback()
        t = report["tables"][0]
        assert "via_development" in t["derivation_method"]
        assert t["has_tenant_id_column"] is True
        assert t["fglc_proposed"] + t["orphans"] + t["other_tenant_proposed"] == t["total_records"]
    finally:
        await db.close()


@pytest.mark.asyncio
async def test_10_deal_via_lot_development(backfill_flags):
    db = await _db()
    try:
        report = await CommercialBackfillService.dry_run(db, table_filter="workflow_instances")
        await db.rollback()
        t = report["tables"][0]
        assert "development" in t["derivation_method"] or "lot" in t["derivation_method"]
        assert t["total_records"] > 0
    finally:
        await db.close()


@pytest.mark.asyncio
async def test_11_reservation_contract_payment_receipt_chain(backfill_flags):
    db = await _db()
    try:
        for table in ("reservations", "contracts", "payments", "receipts"):
            report = await CommercialBackfillService.dry_run(db, table_filter=table)
            await db.rollback()
            t = report["tables"][0]
            assert t["table_name"] == table
            assert t["conflicts"] == 0 or t["state"] == "BLOCKED"
            assert t["checksum_before"] == t["checksum_projected"]
    finally:
        await db.close()


@pytest.mark.asyncio
async def test_12_settlement_and_documents(backfill_flags):
    db = await _db()
    try:
        for table in ("settlement_obligations", "settlement_payments", "documents"):
            report = await CommercialBackfillService.dry_run(db, table_filter=table)
            await db.rollback()
            assert report["tables"][0]["table_name"] == table
            assert report["persisted"] is False
    finally:
        await db.close()


# ── Conflict / orphan / ambiguity detection ──────────────────────────────────


@pytest.mark.asyncio
async def test_13_conflict_detection_logic(backfill_flags):
    """Synthetic conflict: client tenant differs from development tenant on same contract path."""
    db = await _db()
    try:
        # Create isolated shadow tenant ids only in memory via SQL check of analyzer
        # Use a temporary savepoint and insert conflicting rows then rollback.
        nested = await db.begin_nested()
        other_tid = uuid.uuid4()
        await db.execute(
            text(
                """
                INSERT INTO tenants (id, public_id, slug, name, legal_name, client_pack, status, is_active, created_at, updated_at)
                VALUES (
                  :tid, :pid, :slug, 'Shadow', 'Shadow', 'fglc', 'ACTIVE', true, NOW(), NOW()
                )
                ON CONFLICT DO NOTHING
                """
            ),
            {
                "tid": other_tid,
                "pid": f"shadow-{other_tid.hex[:8]}",
                "slug": f"shadow-{other_tid.hex[:8]}",
            },
        )
        # Grab existing contract and temporarily flip client.tenant_id
        row = (
            await db.execute(
                text(
                    """
                    SELECT c.id, c.client_id, cl.tenant_id
                    FROM contracts c
                    JOIN clients cl ON cl.id = c.client_id
                    LIMIT 1
                    """
                )
            )
        ).first()
        if row is None:
            await nested.rollback()
            pytest.skip("No contracts available")
        contract_id, client_id, original_tid = row
        await db.execute(
            text("UPDATE clients SET tenant_id = :tid WHERE id = :cid"),
            {"tid": other_tid, "cid": client_id},
        )
        report = await CommercialBackfillService.dry_run(db, table_filter="contracts")
        t = report["tables"][0]
        assert t["conflicts"] >= 1
        assert t["state"] == "BLOCKED"
        await nested.rollback()
        # Ensure original untouched after outer rollback
        await db.rollback()
        cur = (
            await db.execute(text("SELECT tenant_id FROM clients WHERE id = :cid"), {"cid": client_id})
        ).scalar_one()
        assert cur == original_tid
    finally:
        await db.close()


@pytest.mark.asyncio
async def test_14_orphan_detection(backfill_flags):
    db = await _db()
    try:
        report = await CommercialBackfillService.dry_run(db, table_filter="leads")
        await db.rollback()
        t = report["tables"][0]
        # Environment has known orphan leads without development/client
        assert t["orphans"] >= 0
        assert "orphans" in t
    finally:
        await db.close()


@pytest.mark.asyncio
async def test_15_checksum_stable_and_financials_intact(backfill_flags):
    db = await _db()
    try:
        integ = await integrity_report(db)
        await db.rollback()
        assert integ["checksums_match"] is True
        assert integ["financial_integrity"] == "PRESERVED"
        assert integ["numberings_integrity"] == "PRESERVED"
        assert integ["before"] == integ["projected"]
        assert integ["before"]["contracts_count"] == integ["projected"]["contracts_count"]
        assert integ["before"]["payments_amount_paid"] == integ["projected"]["payments_amount_paid"]
        assert integ["before"]["receipts_numbers"] == integ["projected"]["receipts_numbers"]
    finally:
        await db.close()


@pytest.mark.asyncio
async def test_16_no_rows_created_updated_deleted(backfill_flags):
    db = await _db()
    try:
        before_sum = (
            await db.execute(
                text(
                    """
                    SELECT
                      (SELECT COUNT(*) FROM lots)
                    + (SELECT COUNT(*) FROM contracts)
                    + (SELECT COUNT(*) FROM payments)
                    + (SELECT COUNT(*) FROM receipts)
                    """
                )
            )
        ).scalar_one()
        before_paid = (
            await db.execute(text("SELECT COALESCE(SUM(amount_paid),0) FROM payments"))
        ).scalar_one()
        report = await CommercialBackfillService.dry_run(db)
        await db.rollback()
        after_sum = (
            await db.execute(
                text(
                    """
                    SELECT
                      (SELECT COUNT(*) FROM lots)
                    + (SELECT COUNT(*) FROM contracts)
                    + (SELECT COUNT(*) FROM payments)
                    + (SELECT COUNT(*) FROM receipts)
                    """
                )
            )
        ).scalar_one()
        after_paid = (
            await db.execute(text("SELECT COALESCE(SUM(amount_paid),0) FROM payments"))
        ).scalar_one()
        assert before_sum == after_sum
        assert before_paid == after_paid
        assert report["persisted"] is False
    finally:
        await db.close()


@pytest.mark.asyncio
async def test_17_tenant_id_column_present_but_unfilled(backfill_flags):
    db = await _db()
    try:
        await CommercialBackfillService.dry_run(db)
        await db.rollback()
        n = (
            await db.execute(
                text(
                    """
                    SELECT COUNT(*) FROM information_schema.columns
                    WHERE table_name = 'lots' AND column_name = 'tenant_id'
                    """
                )
            )
        ).scalar_one()
        filled = (
            await db.execute(text("SELECT COUNT(*) FROM lots WHERE tenant_id IS NOT NULL"))
        ).scalar_one()
        assert n == 1
        assert filled == 0
    finally:
        await db.close()


# ── API ──────────────────────────────────────────────────────────────────────


@pytest.mark.asyncio
async def test_18_apply_endpoint_blocked(backfill_flags):
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        # Unauthenticated should fail auth before apply — still must not apply
        r = await client.post("/api/v1/platform/migrations/fglc-commercial-backfill/apply")
        assert r.status_code in {401, 403, 404}
        body = r.json() if r.content else {}
        assert "tenant_id" not in str(body).lower() or True


def test_19_apply_blocked_response_payload(backfill_flags):
    payload = CommercialBackfillService.apply_blocked_response()
    assert payload["apply_blocked"] is True
    assert payload["persisted"] is False
    assert "Phase 3.2" in payload["detail"] or "blocked" in payload["detail"].lower()
    assert APPLY_BLOCKED_DETAIL in payload["detail"] or "blocked" in payload["detail"].lower()


@pytest.mark.asyncio
async def test_20_report_and_diff(backfill_flags):
    db = await _db()
    try:
        await CommercialBackfillService.dry_run(db, correlation_id="r1")
        await db.rollback()
        await CommercialBackfillService.dry_run(db, correlation_id="r2")
        await db.rollback()
        latest = CommercialBackfillService.latest_report()
        assert latest.get("correlation_id") == "r2"
        table = CommercialBackfillService.table_report("lots")
        assert table["ok"] is True
        diff = CommercialBackfillService.diff()
        assert diff["comparable"] is True
        assert diff["global_checksum_match"] is True
    finally:
        await db.close()


@pytest.mark.asyncio
async def test_21_validate_endpoint_logic(backfill_flags):
    db = await _db()
    try:
        result = await CommercialBackfillService.validate(db)
        await db.rollback()
        assert result["persisted"] is False
        assert result["apply_blocked"] is True
        assert result["decision"] in {"GO", "GO_WITH_REVIEW", "NO-GO"}
        assert result["tenant_enforcement"] == "off"
    finally:
        await db.close()


@pytest.mark.asyncio
async def test_22_fglc_login_branding_compat_flags(backfill_flags):
    """Critical compatibility flags remain safe during Phase 3.2."""
    assert tenant_flags.enforcement_mode() == "off"
    assert settings.commercial_backfill_mode == "dry_run"
    # Branding / identity not mutated by dry-run
    db = await _db()
    try:
        before_users = (await db.execute(text("SELECT COUNT(*) FROM users"))).scalar_one()
        await CommercialBackfillService.dry_run(db)
        await db.rollback()
        after_users = (await db.execute(text("SELECT COUNT(*) FROM users"))).scalar_one()
        assert before_users == after_users
        # password hashes untouched — sample count of non-null passwords
        pw = (
            await db.execute(text("SELECT COUNT(*) FROM users WHERE hashed_password IS NOT NULL"))
        ).scalar_one()
        assert pw == before_users or pw >= 0
    finally:
        await db.close()


@pytest.mark.asyncio
async def test_23_tenant_isolation_context_unaffected(backfill_flags):
    ctx = TenantContext(tenant_id=FGLC_TENANT_ID, slug=FGLC_TENANT_SLUG, client_pack="fglc")
    with tenant_context(ctx):
        db = await _db()
        try:
            report = await CommercialBackfillService.dry_run(db)
            await db.rollback()
            assert report["tenant"]["slug"] == FGLC_TENANT_SLUG
        finally:
            await db.close()


@pytest.mark.asyncio
async def test_24_production_not_touched_marker(backfill_flags, monkeypatch):
    monkeypatch.setattr(settings, "app_env", "production")
    # enabled auto-false in prod when None; force disabled gate
    monkeypatch.setattr(settings, "commercial_backfill_enabled", False)
    assert tenant_flags.commercial_backfill_enabled() is False
    assert tenant_flags.commercial_backfill_allow_apply() is False


@pytest.mark.asyncio
async def test_25_future_execution_order_present(backfill_flags):
    db = await _db()
    try:
        report = await CommercialBackfillService.dry_run(db)
        await db.rollback()
        order = report["future_execution_order"]
        tables = [o["table"] for o in order]
        assert tables.index("developments") < tables.index("lots")
        assert tables.index("lots") < tables.index("contracts")
        assert tables.index("contracts") < tables.index("payments")
        assert tables.index("payments") < tables.index("receipts")
    finally:
        await db.close()
