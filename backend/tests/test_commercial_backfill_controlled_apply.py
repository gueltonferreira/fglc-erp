"""Phase 3.4 — Controlled Apply flow tests (live writes never executed)."""

from __future__ import annotations

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import text

from app.core import tenant_flags
from app.core.config import settings
from app.core.database import AsyncSessionLocal
from app.main import app
from app.modules.commercial_backfill.apply.audit_logger import AuditLogger
from app.modules.commercial_backfill.apply.checkpoint_manager import CheckpointManager
from app.modules.commercial_backfill.apply.controlled_apply import (
    ControlledApplyController,
    controlled_apply_live_enabled,
)
from app.modules.commercial_backfill.apply.controlled_constants import (
    DUAL_CONFIRM_PHRASE,
    DUAL_CONFIRM_PHRASE_2,
)
from app.modules.commercial_backfill.apply.readiness import ApplyNotAllowedError
from app.modules.commercial_backfill.apply.resume_engine import ResumeEngine
from app.modules.commercial_backfill.apply.rollback_manager import RollbackManager
from app.modules.commercial_backfill.apply.transaction_manager import TransactionManager
from app.modules.commercial_backfill.services.orphan_service import clear_orphan_reports


@pytest.fixture
def controlled_flags(monkeypatch):
    monkeypatch.setattr(settings, "tenant_foundations_enabled", True)
    monkeypatch.setattr(settings, "commercial_backfill_enabled", True)
    monkeypatch.setattr(settings, "commercial_backfill_mode", "dry_run")
    monkeypatch.setattr(settings, "commercial_backfill_allow_apply", False)
    monkeypatch.setattr(settings, "tenant_enforcement", "off")
    monkeypatch.setattr(settings, "app_env", "development")
    clear_orphan_reports()
    AuditLogger.clear()
    CheckpointManager.clear()
    RollbackManager.clear()
    ResumeEngine.clear()
    TransactionManager.clear()
    ControlledApplyController.clear()


async def _db():
    return AsyncSessionLocal()


@pytest.mark.asyncio
async def test_01_prepare_confirm_start_rehearsal_no_writes(controlled_flags):
    db = await _db()
    try:
        before = (await db.execute(text("SELECT COUNT(*) FROM lots"))).scalar_one()
        paid_before = (
            await db.execute(text("SELECT COALESCE(SUM(amount_paid),0) FROM payments"))
        ).scalar_one()
        prep = await ControlledApplyController.prepare(db)
        await db.rollback()
        assert prep["state"] == "prepared"
        assert prep["apply_executed"] is False
        conf = ControlledApplyController.confirm(
            phrase=DUAL_CONFIRM_PHRASE,
            phrase_2=DUAL_CONFIRM_PHRASE_2,
            operator="tester",
        )
        assert conf["state"] == "confirmed"
        started = await ControlledApplyController.start(db, max_batches=3)
        await db.rollback()
        assert started["apply_executed"] is False
        assert started["tenant_id_written"] is False
        assert started["rows_updated"] == 0
        assert started["live_enabled"] is False
        after = (await db.execute(text("SELECT COUNT(*) FROM lots"))).scalar_one()
        paid_after = (
            await db.execute(text("SELECT COALESCE(SUM(amount_paid),0) FROM payments"))
        ).scalar_one()
        assert before == after
        assert paid_before == paid_after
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
        assert lots_tid == 1
        assert lots_filled == 0
    finally:
        await db.close()


@pytest.mark.asyncio
async def test_02_start_requires_confirm(controlled_flags):
    db = await _db()
    try:
        await ControlledApplyController.prepare(db)
        await db.rollback()
        with pytest.raises(ApplyNotAllowedError, match="Confirmation"):
            await ControlledApplyController.start(db, max_batches=1)
    finally:
        await db.close()


@pytest.mark.asyncio
async def test_03_force_live_blocked(controlled_flags):
    db = await _db()
    try:
        await ControlledApplyController.prepare(db)
        await db.rollback()
        ControlledApplyController.confirm(
            phrase=DUAL_CONFIRM_PHRASE, phrase_2=DUAL_CONFIRM_PHRASE_2
        )
        with pytest.raises(ApplyNotAllowedError, match="operational|LIVE"):
            await ControlledApplyController.start(db, max_batches=1, force_live=True)
    finally:
        await db.close()


@pytest.mark.asyncio
async def test_04_pause_resume_rollback(controlled_flags):
    db = await _db()
    try:
        await ControlledApplyController.prepare(db)
        await db.rollback()
        ControlledApplyController.confirm(
            phrase=DUAL_CONFIRM_PHRASE, phrase_2=DUAL_CONFIRM_PHRASE_2
        )
        # Mark running then pause via state (pause from confirmed allowed)
        ControlledApplyController._update(state="running", paused=False)
        paused = ControlledApplyController.pause()
        assert paused["state"] == "paused"
        resumed = await ControlledApplyController.resume(db, max_batches=2)
        await db.rollback()
        assert resumed["apply_executed"] is False
        rb = await ControlledApplyController.rollback(db, reason="test")
        await db.rollback()
        assert rb["state"] == "rolled_back"
        assert rb["tenant_id_written"] is False
        assert rb["rollback"]["executed_against_db"] is False
    finally:
        await db.close()


@pytest.mark.asyncio
async def test_05_verify_pass(controlled_flags):
    db = await _db()
    try:
        await ControlledApplyController.prepare(db)
        await db.rollback()
        ControlledApplyController.confirm(
            phrase=DUAL_CONFIRM_PHRASE, phrase_2=DUAL_CONFIRM_PHRASE_2
        )
        await ControlledApplyController.start(db, max_batches=2)
        await db.rollback()
        result = await ControlledApplyController.verify(db)
        await db.rollback()
        assert result["ok"] is True
        assert result["apply_executed"] is False
        assert result["tenant_id_written"] is False
    finally:
        await db.close()


@pytest.mark.asyncio
async def test_06_bad_confirm_rejected(controlled_flags):
    db = await _db()
    try:
        await ControlledApplyController.prepare(db)
        await db.rollback()
        with pytest.raises(ApplyNotAllowedError, match="Dual confirmation"):
            ControlledApplyController.confirm(phrase="nope", phrase_2="nope")
    finally:
        await db.close()


def test_07_live_flag_and_allow_apply_false(controlled_flags):
    assert controlled_apply_live_enabled() is False
    assert tenant_flags.controlled_apply_live_enabled() is False
    assert tenant_flags.commercial_backfill_allow_apply() is False
    assert tenant_flags.enforcement_mode() == "off"


@pytest.mark.asyncio
async def test_08_execute_live_blocked(controlled_flags):
    with pytest.raises(ApplyNotAllowedError):
        ControlledApplyController.execute_live()


@pytest.mark.asyncio
async def test_09_users_intact(controlled_flags):
    db = await _db()
    try:
        before = (await db.execute(text("SELECT COUNT(*) FROM users"))).scalar_one()
        await ControlledApplyController.prepare(db)
        ControlledApplyController.confirm(
            phrase=DUAL_CONFIRM_PHRASE, phrase_2=DUAL_CONFIRM_PHRASE_2
        )
        await ControlledApplyController.start(db, max_batches=2)
        await db.rollback()
        after = (await db.execute(text("SELECT COUNT(*) FROM users"))).scalar_one()
        assert before == after
    finally:
        await db.close()


@pytest.mark.asyncio
async def test_10_api_execute_apply_blocked(controlled_flags):
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        r = await client.post("/api/v1/platform/migrations/fglc-commercial-backfill/execute-apply")
        assert r.status_code in {401, 403, 404}


@pytest.mark.asyncio
async def test_11_status_idle_components_ready(controlled_flags):
    st = ControlledApplyController.status()
    assert st["state"] == "idle"
    assert st["execution_flow"] == "READY"
    assert st["components"]["BatchProcessing"] == "READY"
    assert st["apply_executed"] is False


@pytest.mark.asyncio
async def test_12_flow_components_ready_after_prepare(controlled_flags):
    db = await _db()
    try:
        st = await ControlledApplyController.prepare(db)
        await db.rollback()
        assert st["execution_flow"] == "READY"
        assert st["components"]["Rollback"] == "READY"
        assert st["components"]["Resume"] == "READY"
    finally:
        await db.close()
