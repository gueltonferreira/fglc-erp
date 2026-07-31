"""Phase 3.3 — Apply preparation readiness tests (zero commercial writes)."""

from __future__ import annotations

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import text

from app.core import tenant_flags
from app.core.config import settings
from app.core.database import AsyncSessionLocal
from app.main import app
from app.modules.commercial_backfill.apply.audit_logger import AuditLogger
from app.modules.commercial_backfill.apply.batch_executor import BatchExecutor
from app.modules.commercial_backfill.apply.checkpoint_manager import CheckpointManager
from app.modules.commercial_backfill.apply.engine import BackfillApplyEngine
from app.modules.commercial_backfill.apply.progress_tracker import ProgressTracker
from app.modules.commercial_backfill.apply.readiness import ApplyNotAllowedError
from app.modules.commercial_backfill.apply.resume_engine import ResumeEngine
from app.modules.commercial_backfill.apply.rollback_manager import RollbackManager
from app.modules.commercial_backfill.apply.transaction_manager import TransactionManager
from app.modules.commercial_backfill.services.orphan_service import clear_orphan_reports


@pytest.fixture
def apply_prep_flags(monkeypatch):
    monkeypatch.setattr(settings, "tenant_foundations_enabled", True)
    monkeypatch.setattr(settings, "commercial_backfill_enabled", True)
    monkeypatch.setattr(settings, "commercial_backfill_mode", "dry_run")
    monkeypatch.setattr(settings, "commercial_backfill_allow_apply", False)
    monkeypatch.setattr(settings, "commercial_backfill_batch_size", 500)
    monkeypatch.setattr(settings, "tenant_enforcement", "off")
    monkeypatch.setattr(settings, "app_env", "development")
    clear_orphan_reports()
    AuditLogger.clear()
    CheckpointManager.clear()
    RollbackManager.clear()
    ResumeEngine.clear()
    TransactionManager.clear()


async def _db():
    return AsyncSessionLocal()


@pytest.mark.asyncio
async def test_01_prepare_apply_no_writes(apply_prep_flags):
    db = await _db()
    try:
        before_paid = (
            await db.execute(text("SELECT COALESCE(SUM(amount_paid),0) FROM payments"))
        ).scalar_one()
        before_lots = (await db.execute(text("SELECT COUNT(*) FROM lots"))).scalar_one()
        report = await BackfillApplyEngine.prepare_apply(db)
        await db.rollback()
        after_paid = (
            await db.execute(text("SELECT COALESCE(SUM(amount_paid),0) FROM payments"))
        ).scalar_one()
        after_lots = (await db.execute(text("SELECT COUNT(*) FROM lots"))).scalar_one()
        assert report["ok"] is True
        assert report["persisted"] is False
        assert report["apply_executed"] is False
        assert report["tenant_id_written"] is False
        assert report["apply_blocked"] is True
        assert report["persistence_guard"]["unchanged"] is True
        assert before_paid == after_paid
        assert before_lots == after_lots
        assert all(v == "READY" for v in report["components"].values())
    finally:
        await db.close()


@pytest.mark.asyncio
async def test_02_validate_apply_pass(apply_prep_flags):
    db = await _db()
    try:
        result = await BackfillApplyEngine.validate_apply(db)
        await db.rollback()
        assert result["ok"] is True
        assert result["apply_allowed"] is False
        assert result["tenant_id_written"] is False
        assert all(c["ok"] for c in result["checks"])
    finally:
        await db.close()


@pytest.mark.asyncio
async def test_03_simulate_apply_zero_updates(apply_prep_flags):
    db = await _db()
    try:
        await BackfillApplyEngine.prepare_apply(db)
        await db.rollback()
        sim = await BackfillApplyEngine.simulate_apply(db, max_checkpoints=2)
        await db.rollback()
        assert sim["rows_updated"] == 0
        assert sim["tenant_id_written"] is False
        assert sim["persisted"] is False
        assert all(s["written"] is False for s in sim["simulated_checkpoints"])
    finally:
        await db.close()


def test_04_estimates(apply_prep_flags):
    runtime = BackfillApplyEngine.estimate_runtime()
    batches = BackfillApplyEngine.estimate_batches()
    assert runtime["total_rows"] == 20263
    assert batches["batch_size"] == 500
    assert batches["batch_count"] == 41
    assert runtime["estimated_duration_seconds"] > 0


@pytest.mark.asyncio
async def test_05_checkpoints_resume_rollback_ready(apply_prep_flags):
    db = await _db()
    try:
        await BackfillApplyEngine.prepare_apply(db)
        await db.rollback()
        cp = BackfillApplyEngine.show_checkpoints()
        assert cp["ready"] is True
        assert cp["persisted_to_db"] is False
        assert cp["total"] > 0
        rb = BackfillApplyEngine.rollback_status()
        assert rb["ready"] is True
        assert rb["executed"] is False
        rs = BackfillApplyEngine.resume_status()
        assert rs["ready"] is True
        assert rs["can_resume_in_phase_3_3"] is False
    finally:
        await db.close()


def test_06_execute_paths_blocked(apply_prep_flags):
    with pytest.raises(ApplyNotAllowedError):
        BackfillApplyEngine.execute_apply()
    with pytest.raises(ApplyNotAllowedError):
        BatchExecutor.execute_batch()
    with pytest.raises(ApplyNotAllowedError):
        TransactionManager.begin()
    with pytest.raises(ApplyNotAllowedError):
        TransactionManager.commit()
    with pytest.raises(ApplyNotAllowedError):
        RollbackManager.execute_rollback()
    with pytest.raises(ApplyNotAllowedError):
        ResumeEngine.resume_apply()


@pytest.mark.asyncio
async def test_07_tenant_id_column_nullable_unfilled_on_lots(apply_prep_flags):
    db = await _db()
    try:
        await BackfillApplyEngine.prepare_apply(db)
        await BackfillApplyEngine.simulate_apply(db)
        await db.rollback()
        n = (
            await db.execute(
                text(
                    """
                    SELECT COUNT(*) FROM information_schema.columns
                    WHERE table_name='lots' AND column_name='tenant_id'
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


@pytest.mark.asyncio
async def test_08_integrity_preserved(apply_prep_flags):
    db = await _db()
    try:
        report = await BackfillApplyEngine.prepare_apply(db)
        await db.rollback()
        assert report["integrity"]["checksums_match"] is True
        assert report["integrity"]["financial_integrity"] == "PRESERVED"
        assert report["integrity"]["numberings_integrity"] == "PRESERVED"
    finally:
        await db.close()


def test_09_enforcement_off_allow_apply_false(apply_prep_flags):
    assert tenant_flags.enforcement_mode() == "off"
    assert tenant_flags.commercial_backfill_allow_apply() is False


@pytest.mark.asyncio
async def test_10_users_passwords_intact(apply_prep_flags):
    db = await _db()
    try:
        before = (await db.execute(text("SELECT COUNT(*) FROM users"))).scalar_one()
        pw = (
            await db.execute(text("SELECT COUNT(*) FROM users WHERE hashed_password IS NOT NULL"))
        ).scalar_one()
        await BackfillApplyEngine.prepare_apply(db)
        await BackfillApplyEngine.validate_apply(db)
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
async def test_11_execute_apply_endpoint_blocked(apply_prep_flags):
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        r = await client.post("/api/v1/platform/migrations/fglc-commercial-backfill/execute-apply")
        assert r.status_code in {401, 403, 404}


@pytest.mark.asyncio
async def test_12_batch_sql_templates_not_executed(apply_prep_flags):
    plan = BatchExecutor.plan_batches(table_name="lots", row_count=1038, batch_size=500)
    assert plan["executed"] is False
    assert plan["rows_updated"] == 0
    assert plan["batch_count"] == 3
    assert all(b["would_execute"] is False for b in plan["batches"])
    assert "NOT EXECUTED" in plan["batches"][0]["sql_template"]


@pytest.mark.asyncio
async def test_13_progress_tracks_simulation_only(apply_prep_flags):
    ProgressTracker.reset(total_rows=1000, batches_total=2)
    ProgressTracker.record_simulation(rows=500, batches=1)
    snap = ProgressTracker.snapshot()
    assert snap["updated_rows"] == 0
    assert snap["simulated_rows"] == 500
    assert snap["writes_performed"] is False


@pytest.mark.asyncio
async def test_14_audit_logger_in_memory(apply_prep_flags):
    db = await _db()
    try:
        await BackfillApplyEngine.prepare_apply(db)
        await db.rollback()
        st = AuditLogger.status()
        assert st["ready"] is True
        assert st["persists_to_database"] is False
        assert st["event_count"] > 0
    finally:
        await db.close()


@pytest.mark.asyncio
async def test_15_dry_run_comparator(apply_prep_flags):
    db = await _db()
    try:
        result = await BackfillApplyEngine.compare_dry_runs(db)
        await db.rollback()
        assert result["checksum_match"] is True
        assert result["writes"] is False
    finally:
        await db.close()


def test_16_component_status_all_ready(apply_prep_flags):
    status = BackfillApplyEngine.component_status()
    assert status["BackfillApplyEngine"] == "READY"
    assert status["BatchExecutor"]["ready"] is True
    assert status["apply_allowed"] is False
