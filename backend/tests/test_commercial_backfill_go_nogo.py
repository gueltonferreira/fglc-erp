"""Phase 3.6 — blocker elimination + GO/NO-GO revalidation (zero commercial fills)."""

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
from app.modules.commercial_backfill.apply.controlled_apply import ControlledApplyController
from app.modules.commercial_backfill.apply.go_nogo_constants import DECISION_GO
from app.modules.commercial_backfill.apply.go_nogo_gate import GoNoGoGate
from app.modules.commercial_backfill.apply.operational_gate import OperationalExecutionGate
from app.modules.commercial_backfill.apply.readiness import ApplyNotAllowedError
from app.modules.commercial_backfill.apply.resume_engine import ResumeEngine
from app.modules.commercial_backfill.apply.rollback_manager import RollbackManager
from app.modules.commercial_backfill.apply.transaction_manager import TransactionManager
from app.modules.commercial_backfill.services.orphan_service import clear_orphan_reports


@pytest.fixture
def go_nogo_flags(monkeypatch):
    monkeypatch.setattr(settings, "tenant_foundations_enabled", True)
    monkeypatch.setattr(settings, "commercial_backfill_enabled", True)
    monkeypatch.setattr(settings, "commercial_backfill_mode", "dry_run")
    monkeypatch.setattr(settings, "commercial_backfill_allow_apply", False)
    monkeypatch.setattr(settings, "commercial_backfill_backup_certified", False)
    monkeypatch.setattr(settings, "commercial_backfill_staging_window_approved", False)
    monkeypatch.setattr(settings, "tenant_enforcement", "off")
    monkeypatch.setattr(settings, "app_env", "development")
    clear_orphan_reports()
    AuditLogger.clear()
    CheckpointManager.clear()
    RollbackManager.clear()
    ResumeEngine.clear()
    TransactionManager.clear()
    ControlledApplyController.clear()
    GoNoGoGate.clear()


async def _db():
    return AsyncSessionLocal()


@pytest.mark.asyncio
async def test_01_schema_nullable_present_no_fills(go_nogo_flags):
    db = await _db()
    try:
        lots_col = (
            await db.execute(
                text(
                    """
                    SELECT COUNT(*) FROM information_schema.columns
                    WHERE table_schema='public' AND table_name='lots'
                      AND column_name='tenant_id'
                    """
                )
            )
        ).scalar_one()
        assert lots_col == 1
        filled = (
            await db.execute(text("SELECT COUNT(*) FROM lots WHERE tenant_id IS NOT NULL"))
        ).scalar_one()
        assert filled == 0
    finally:
        await db.close()


@pytest.mark.asyncio
async def test_02_go_nogo_zero_blockers(go_nogo_flags):
    db = await _db()
    try:
        before_paid = (
            await db.execute(text("SELECT COALESCE(SUM(amount_paid),0) FROM payments"))
        ).scalar_one()
        report = await GoNoGoGate.evaluate(db)
        await db.rollback()
        assert report["decision"] == DECISION_GO
        assert report["blocker_count"] == 0
        assert report["ready_for_production_apply"] is True
        assert report["apply_permitted"] is False
        assert report["apply_executed"] is False
        assert report["tenant_id_written"] is False
        assert report["operational_gate_count"] >= 1  # backup/staging still open
        assert report["components"]["Rollback"] == "READY"
        assert report["components"]["Resume"] == "READY"
        after_paid = (
            await db.execute(text("SELECT COALESCE(SUM(amount_paid),0) FROM payments"))
        ).scalar_one()
        assert before_paid == after_paid
        filled = (
            await db.execute(text("SELECT COUNT(*) FROM lots WHERE tenant_id IS NOT NULL"))
        ).scalar_one()
        assert filled == 0
    finally:
        await db.close()


def test_03_operational_gate_blocks_execution(go_nogo_flags):
    st = OperationalExecutionGate.status()
    assert st["ready"] is False
    codes = {c["code"] for c in st["failed"]}
    assert "backup_certified" in codes
    assert "staging_window_approved" in codes
    with pytest.raises(ApplyNotAllowedError, match="operational execution gate"):
        OperationalExecutionGate.assert_execution_allowed(operation="test")


@pytest.mark.asyncio
async def test_04_execute_endpoints_blocked(go_nogo_flags):
    with pytest.raises(ApplyNotAllowedError):
        ControlledApplyController.execute_live()
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        r = await client.post("/api/v1/platform/migrations/fglc-commercial-backfill/execute-apply")
        assert r.status_code in {401, 403, 404}


def test_05_flags_unchanged(go_nogo_flags):
    assert tenant_flags.commercial_backfill_allow_apply() is False
    assert tenant_flags.controlled_apply_live_enabled() is False
    assert tenant_flags.enforcement_mode() == "off"
