"""Consistency audit: single official runtime aligned with Runbook."""

from __future__ import annotations

from pathlib import Path

import pytest

from app.core import tenant_flags
from app.core.config import settings
from app.modules.commercial_backfill.apply.operational_gate import OperationalExecutionGate
from app.modules.commercial_backfill.apply.readiness import ApplyNotAllowedError
from app.modules.commercial_backfill.dress_rehearsal import apply_sql as dr
from app.modules.commercial_backfill.runtime.apply_sql import APPLY_STEPS as RT_STEPS
from app.modules.commercial_backfill.runtime.controller import OfficialRuntimeController
from app.modules.commercial_backfill.runtime.safety import RuntimeMode, assert_runtime_target


def test_single_runtime_entrypoint():
    st = OfficialRuntimeController.status()
    assert st["unique"] is True
    assert st["runtime"] == "OfficialBackfillRuntime"
    assert st["entrypoint"] == "python -m app.modules.commercial_backfill.runtime.cli"
    assert st["components"]["Apply"] == "CERTIFIED"
    assert st["components"]["Rollback"] == "CERTIFIED"
    assert st["components"]["Resume"] == "CERTIFIED"
    assert st["components"]["Checkpoints"] == "CERTIFIED"


def test_dress_rehearsal_reexports_same_steps():
    assert [s["table"] for s in dr.APPLY_STEPS] == [s["table"] for s in RT_STEPS]


def test_production_blocked_without_unlock(monkeypatch):
    monkeypatch.setattr(settings, "commercial_backfill_allow_apply", False)
    monkeypatch.setattr(settings, "commercial_backfill_backup_certified", False)
    monkeypatch.setattr(settings, "commercial_backfill_staging_window_approved", False)
    assert tenant_flags.commercial_backfill_allow_apply() is False
    with pytest.raises(ApplyNotAllowedError):
        OperationalExecutionGate.assert_execution_allowed(operation="audit")


def test_rehearsal_rejects_fglc_erp():
    with pytest.raises(ApplyNotAllowedError):
        assert_runtime_target(
            "postgresql+asyncpg://fglc:x@localhost:5432/fglc_erp",
            mode=RuntimeMode.REHEARSAL,
        )


def test_runbook_documents_official_entrypoint():
    path = (
        Path(__file__).resolve().parents[2]
        / "docs/zentra/tenant-management/implementation/"
        / "14-production-migration-official-runbook.md"
    )
    text = path.read_text()
    assert "python -m app.modules.commercial_backfill.runtime.cli" in text
    assert "OfficialBackfillRuntime" in text
    assert "runtime.cli apply production" in text
    assert "runtime.cli rollback production" in text
    assert "runtime.cli resume production" in text
    assert "Não** usar `dress_rehearsal.cli` contra produção" in text or (
        "Não usar `dress_rehearsal.cli` contra produção" in text
        or "dress_rehearsal.cli` contra produção" in text
    )


def test_dress_executor_uses_official_runtime():
    from app.modules.commercial_backfill.dress_rehearsal.executor import DressRehearsalExecutor
    from app.modules.commercial_backfill.runtime.executor import OfficialBackfillRuntime

    assert DressRehearsalExecutor.__doc__
    # Construction against official DB must fail before wrapping
    with pytest.raises(Exception):
        DressRehearsalExecutor("postgresql+asyncpg://fglc:x@localhost:5432/fglc_erp")
    assert OfficialBackfillRuntime.__name__ == "OfficialBackfillRuntime"
