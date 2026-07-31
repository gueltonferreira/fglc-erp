"""Official runtime controller — confirm / apply / pause / resume / rollback / status."""

from __future__ import annotations

import datetime
from typing import Any

from app.core.config import settings
from app.modules.commercial_backfill.apply.controlled_constants import (
    DUAL_CONFIRM_PHRASE,
    DUAL_CONFIRM_PHRASE_2,
)
from app.modules.commercial_backfill.apply.operational_gate import OperationalExecutionGate
from app.modules.commercial_backfill.apply.readiness import ApplyNotAllowedError
from app.modules.commercial_backfill.runtime.apply_sql import APPLY_STEPS
from app.modules.commercial_backfill.runtime.checkpoints import RuntimeCheckpointStore
from app.modules.commercial_backfill.runtime.executor import OfficialBackfillRuntime
from app.modules.commercial_backfill.runtime.safety import RuntimeMode, database_name_from_url


class OfficialRuntimeController:
    """Single official flow used by production Runbook and dress rehearsal."""

    RUNTIME_NAME = "OfficialBackfillRuntime"

    @classmethod
    def status(cls) -> dict[str, Any]:
        cp = RuntimeCheckpointStore.status()
        return {
            "ok": True,
            "runtime": cls.RUNTIME_NAME,
            "unique": True,
            "components": {
                "Apply": "CERTIFIED",
                "Rollback": "CERTIFIED",
                "Resume": "CERTIFIED",
                "Checkpoints": "CERTIFIED",
            },
            "total_steps": len(APPLY_STEPS),
            "checkpoint": cp,
            "operational_gate": OperationalExecutionGate.status(),
            "entrypoint": "python -m app.modules.commercial_backfill.runtime.cli",
        }

    @classmethod
    def confirm(
        cls,
        *,
        phrase: str,
        phrase_2: str,
        operator: str | None = None,
        mode: str = RuntimeMode.PRODUCTION.value,
    ) -> dict[str, Any]:
        if phrase != DUAL_CONFIRM_PHRASE or phrase_2 != DUAL_CONFIRM_PHRASE_2:
            raise ApplyNotAllowedError("Dual confirmation failed")
        cur = RuntimeCheckpointStore.load()
        RuntimeCheckpointStore.save(
            {
                **cur,
                "state": "confirmed",
                "confirmed": True,
                "confirmed_by": operator or "unknown",
                "confirmed_at": datetime.datetime.now(datetime.UTC).isoformat(),
                "mode": mode,
                "next_step_index": int(cur.get("next_step_index") or 0),
                "completed_steps": cur.get("completed_steps") or [],
            }
        )
        return cls.status()

    @classmethod
    def pause(cls) -> dict[str, Any]:
        cur = RuntimeCheckpointStore.load()
        if cur.get("state") not in {"running", "confirmed", "paused"} and not cur.get("confirmed"):
            raise ApplyNotAllowedError("No active runtime session to pause")
        RuntimeCheckpointStore.save({**cur, "state": "paused"})
        return cls.status()

    @classmethod
    async def apply(
        cls,
        *,
        database_url: str | None = None,
        mode: RuntimeMode = RuntimeMode.PRODUCTION,
        start_index: int | None = None,
        end_index: int | None = None,
    ) -> dict[str, Any]:
        url = database_url or settings.database_url
        if mode == RuntimeMode.PRODUCTION:
            OperationalExecutionGate.assert_execution_allowed(operation="runtime.apply")
        cp = RuntimeCheckpointStore.load()
        if not cp.get("confirmed"):
            raise ApplyNotAllowedError("Confirmation required before Apply")
        RuntimeCheckpointStore.save(
            {
                **cp,
                "state": "running",
                "mode": mode.value,
                "database": database_name_from_url(url),
            }
        )
        rt = OfficialBackfillRuntime(url, mode=mode)
        try:
            start = start_index if start_index is not None else int(cp.get("next_step_index") or 0)
            return await rt.apply_steps(start_index=start, end_index=end_index)
        finally:
            await rt.close()

    @classmethod
    async def resume(
        cls,
        *,
        database_url: str | None = None,
        mode: RuntimeMode = RuntimeMode.PRODUCTION,
    ) -> dict[str, Any]:
        url = database_url or settings.database_url
        if mode == RuntimeMode.PRODUCTION:
            OperationalExecutionGate.assert_execution_allowed(operation="runtime.resume")
        cp = RuntimeCheckpointStore.load()
        if not cp.get("confirmed"):
            raise ApplyNotAllowedError("Cannot resume without confirmed session")
        rt = OfficialBackfillRuntime(url, mode=mode)
        try:
            return await rt.resume()
        finally:
            await rt.close()

    @classmethod
    async def rollback(
        cls,
        *,
        database_url: str | None = None,
        mode: RuntimeMode = RuntimeMode.PRODUCTION,
        reason: str | None = None,
    ) -> dict[str, Any]:
        url = database_url or settings.database_url
        if mode == RuntimeMode.PRODUCTION:
            OperationalExecutionGate.assert_execution_allowed(operation="runtime.rollback")
        rt = OfficialBackfillRuntime(url, mode=mode)
        try:
            result = await rt.rollback_all()
            result["reason"] = reason or "operator_requested"
            return result
        finally:
            await rt.close()
