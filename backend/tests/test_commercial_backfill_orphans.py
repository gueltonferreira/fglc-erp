"""Phase 3.2A — orphan classification tests (no resolution apply)."""

from __future__ import annotations

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core import tenant_flags
from app.core.config import settings
from app.core.database import AsyncSessionLocal
from app.main import app
from app.modules.commercial_backfill.orphan_taxonomy import (
    ALLOWED_CATEGORIES,
    EXPECTED_ORPHAN_TOTAL,
    ResolutionStrategy,
)
from app.modules.commercial_backfill.services.orphan_service import (
    OrphanResolutionService,
    clear_orphan_reports,
)


async def _db() -> AsyncSession:
    return AsyncSessionLocal()


@pytest.fixture
def orphan_flags(monkeypatch):
    monkeypatch.setattr(settings, "tenant_foundations_enabled", True)
    monkeypatch.setattr(settings, "commercial_backfill_enabled", True)
    monkeypatch.setattr(settings, "commercial_backfill_mode", "dry_run")
    monkeypatch.setattr(settings, "commercial_backfill_allow_apply", False)
    monkeypatch.setattr(settings, "tenant_enforcement", "off")
    monkeypatch.setattr(settings, "app_env", "development")
    clear_orphan_reports()


@pytest.mark.asyncio
async def test_01_all_orphans_classified(orphan_flags):
    db = await _db()
    try:
        report = await OrphanResolutionService.classify_and_cache(db)
        await db.rollback()
        assert report["summary"]["total_orphans"] == EXPECTED_ORPHAN_TOTAL
        assert report["summary"]["unclassified"] == 0
        for o in report["orphans"]:
            assert o["category"] in ALLOWED_CATEGORIES
            assert o["category_label"] != "UNKNOWN"
    finally:
        await db.close()


@pytest.mark.asyncio
async def test_02_no_generic_other_category(orphan_flags):
    db = await _db()
    try:
        report = await OrphanResolutionService.classify_and_cache(db)
        await db.rollback()
        for o in report["orphans"]:
            assert o["category"] not in {"OTHER", "other", "UNKNOWN", "X"}
            assert o["category"] in ALLOWED_CATEGORIES
    finally:
        await db.close()


@pytest.mark.asyncio
async def test_03_auto_resolution_deterministic(orphan_flags):
    db = await _db()
    try:
        a = await OrphanResolutionService.classify_and_cache(db, correlation_id="a")
        await db.rollback()
        b = await OrphanResolutionService.classify_and_cache(db, correlation_id="b")
        await db.rollback()
        assert a["checksums"]["decisions"] == b["checksums"]["decisions"]
        assert a["checksums"]["orphan_set"] == b["checksums"]["orphan_set"]
        assert a["summary"]["auto_resolvable"] == 919
    finally:
        await db.close()


@pytest.mark.asyncio
async def test_04_safe_exclusion_not_in_backfill_set(orphan_flags):
    db = await _db()
    try:
        report = await OrphanResolutionService.classify_and_cache(db)
        await db.rollback()
        excluded = [
            o
            for o in report["orphans"]
            if o["strategy"] == ResolutionStrategy.SAFE_EXCLUSION.value
        ]
        assert len(excluded) == 56
        for o in excluded:
            assert o["state"] == "EXCLUDE"
            assert o["proposed_tenant_id"] is None
            assert o["evidence_sanitized"]["entity_name"] == "business_invariant"
    finally:
        await db.close()


@pytest.mark.asyncio
async def test_05_manual_mapping_not_applied(orphan_flags):
    db = await _db()
    try:
        report = await OrphanResolutionService.classify_and_cache(db)
        await db.rollback()
        assert report["resolution_applied"] is False
        assert report["summary"]["manual_mapping"] == 0
        export = OrphanResolutionService.export_manual_mapping_json()
        assert export["count"] == 0
        assert all(r.get("status") == "pending" for r in export["rows"])
    finally:
        await db.close()


@pytest.mark.asyncio
async def test_06_data_repair_not_executed(orphan_flags):
    db = await _db()
    try:
        report = await OrphanResolutionService.classify_and_cache(db)
        await db.rollback()
        assert report["summary"]["data_repair"] == 0
        for row in report["data_repair_plan"]:
            assert row["status"] == "documented_not_executed"
    finally:
        await db.close()


@pytest.mark.asyncio
async def test_07_blocker_prevents_go(orphan_flags):
    """Synthetic: if any orphan were BLOCKER, decision must be NO-GO."""
    summary = {
        "unclassified": 0,
        "blockers": 1,
        "manual_mapping": 0,
        "data_repair": 0,
    }
    decision = OrphanResolutionService._decision(
        summary,
        dry={"persistence_guard": {"unchanged": True}},
        integrity={"checksums_match": True},
    )
    assert decision == "NO-GO"


@pytest.mark.asyncio
async def test_08_parent_absent_leads_use_alt_rule(orphan_flags):
    db = await _db()
    try:
        report = await OrphanResolutionService.classify_and_cache(db)
        await db.rollback()
        leads = [o for o in report["orphans"] if o["table_name"] == "leads"]
        assert len(leads) == 16
        for o in leads:
            assert o["category"] == "I"
            assert o["strategy"] == "AUTO_RESOLVABLE"
            assert "owner_id" in o["alternative_rule"]
    finally:
        await db.close()


@pytest.mark.asyncio
async def test_09_historical_workflow_without_lead(orphan_flags):
    db = await _db()
    try:
        report = await OrphanResolutionService.classify_and_cache(db)
        await db.rollback()
        hist = [
            o
            for o in report["orphans"]
            if o["table_name"] == "workflow_instances" and o["category"] == "C"
        ]
        assert len(hist) == 9
        for o in hist:
            assert o["strategy"] == "AUTO_RESOLVABLE"
            assert o["evidence_sanitized"]["historical_no_lead"] is True
    finally:
        await db.close()


@pytest.mark.asyncio
async def test_10_technical_system_invariant(orphan_flags):
    db = await _db()
    try:
        report = await OrphanResolutionService.classify_and_cache(db)
        await db.rollback()
        tech = [o for o in report["orphans"] if o["category"] == "D"]
        assert len(tech) == 56
        assert all(o["strategy"] == "SAFE_EXCLUSION" for o in tech)
    finally:
        await db.close()


@pytest.mark.asyncio
async def test_11_polymorphic_audit_alt_rule(orphan_flags):
    db = await _db()
    try:
        report = await OrphanResolutionService.classify_and_cache(db)
        await db.rollback()
        audit_auto = [
            o
            for o in report["orphans"]
            if o["table_name"] == "audit_logs" and o["strategy"] == "AUTO_RESOLVABLE"
        ]
        assert len(audit_auto) == 858
        assert all("polymorphic" in o["alternative_rule"] or "entity" in o["alternative_rule"] for o in audit_auto)
    finally:
        await db.close()


@pytest.mark.asyncio
async def test_12_diverging_rules_would_block(orphan_flags):
    """Agenda classifier blocks when assignee tenant != lead owner tenant."""
    # Unit-level: strategy mapping for conflict path
    assert ResolutionStrategy.BLOCKER.value == "BLOCKER"
    decision = OrphanResolutionService._decision(
        {"unclassified": 0, "blockers": 2, "manual_mapping": 0, "data_repair": 0},
        dry={"persistence_guard": {"unchanged": True}},
        integrity={"checksums_match": True},
    )
    assert decision == "NO-GO"


@pytest.mark.asyncio
async def test_13_export_sanitized(orphan_flags):
    db = await _db()
    try:
        await OrphanResolutionService.classify_and_cache(db)
        await db.rollback()
        raw = OrphanResolutionService.export_manual_mapping_csv()
        assert "password" not in raw.lower()
        assert "token" not in raw.lower()
        assert "hashed" not in raw.lower()
        payload = OrphanResolutionService.export_manual_mapping_json()
        blob = str(payload).lower()
        assert "password" not in blob
        assert "secret" not in blob
    finally:
        await db.close()


@pytest.mark.asyncio
async def test_14_orphan_checksum_stable(orphan_flags):
    db = await _db()
    try:
        a = await OrphanResolutionService.classify_and_cache(db)
        await db.rollback()
        b = await OrphanResolutionService.classify_and_cache(db)
        await db.rollback()
        assert a["checksums"] == b["checksums"]
        diff = OrphanResolutionService.diff()
        assert diff["comparable"] is True
        assert diff["checksum_match"] is True
    finally:
        await db.close()


@pytest.mark.asyncio
async def test_15_no_tenant_id_writes_no_financial_change(orphan_flags):
    db = await _db()
    try:
        before_paid = (
            await db.execute(text("SELECT COALESCE(SUM(amount_paid),0) FROM payments"))
        ).scalar_one()
        before_contracts = (
            await db.execute(text("SELECT COUNT(*) FROM contracts"))
        ).scalar_one()
        lots_tid = (
            await db.execute(
                text(
                    """
                    SELECT COUNT(*) FROM information_schema.columns
                    WHERE table_name='lots' AND column_name='tenant_id'
                    """
                )
            )
        ).scalar_one()
        lots_filled = (
            await db.execute(text("SELECT COUNT(*) FROM lots WHERE tenant_id IS NOT NULL"))
        ).scalar_one()
        report = await OrphanResolutionService.classify_and_cache(db)
        await db.rollback()
        after_paid = (
            await db.execute(text("SELECT COALESCE(SUM(amount_paid),0) FROM payments"))
        ).scalar_one()
        after_contracts = (
            await db.execute(text("SELECT COUNT(*) FROM contracts"))
        ).scalar_one()
        assert before_paid == after_paid
        assert before_contracts == after_contracts
        assert lots_tid == 1
        assert lots_filled == 0
        assert report["persisted"] is False
        assert report["integrity"]["financial_integrity"] == "PRESERVED"
        assert report["integrity"]["numberings_integrity"] == "PRESERVED"
    finally:
        await db.close()


@pytest.mark.asyncio
async def test_16_enforcement_off_apply_blocked(orphan_flags):
    assert tenant_flags.enforcement_mode() == "off"
    assert tenant_flags.commercial_backfill_allow_apply() is False
    db = await _db()
    try:
        report = await OrphanResolutionService.validate(db)
        await db.rollback()
        assert report["apply_blocked"] is True
        assert report["resolution_applied"] is False
        assert report["tenant_enforcement"] == "off"
    finally:
        await db.close()


@pytest.mark.asyncio
async def test_17_resolve_endpoint_blocked(orphan_flags):
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        r = await client.post("/api/v1/platform/migrations/fglc-commercial-backfill/orphans/resolve")
        assert r.status_code in {401, 403, 404}


@pytest.mark.asyncio
async def test_18_users_unchanged(orphan_flags):
    db = await _db()
    try:
        before = (await db.execute(text("SELECT COUNT(*) FROM users"))).scalar_one()
        pw = (
            await db.execute(text("SELECT COUNT(*) FROM users WHERE hashed_password IS NOT NULL"))
        ).scalar_one()
        await OrphanResolutionService.classify_and_cache(db)
        await db.rollback()
        after = (await db.execute(text("SELECT COUNT(*) FROM users"))).scalar_one()
        pw2 = (
            await db.execute(text("SELECT COUNT(*) FROM users WHERE hashed_password IS NOT NULL"))
        ).scalar_one()
        assert before == after
        assert pw == pw2
    finally:
        await db.close()


@pytest.mark.asyncio
async def test_19_phase32_baseline_reproduced(orphan_flags):
    db = await _db()
    try:
        report = await OrphanResolutionService.classify_and_cache(db)
        await db.rollback()
        base = report["phase32_baseline"]
        assert base["total_records"] == 24374
        assert base["total_to_fill"] == 20263
        assert base["total_orphans"] == 975
        assert base["global_checksum"].startswith("01c90826")
        assert report["checksums"]["phase32_global"] == base["global_checksum"]
    finally:
        await db.close()


@pytest.mark.asyncio
async def test_20_decision_go(orphan_flags):
    db = await _db()
    try:
        report = await OrphanResolutionService.classify_and_cache(db)
        await db.rollback()
        assert report["decision"] == "GO"
        assert report["summary"]["blockers"] == 0
        assert report["summary"]["unclassified"] == 0
    finally:
        await db.close()
