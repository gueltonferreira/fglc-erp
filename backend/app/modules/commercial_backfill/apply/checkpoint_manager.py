"""Checkpoint manager — readiness plans only (in-memory, no DB)."""

from __future__ import annotations

import datetime
import hashlib
import json
import uuid
from copy import deepcopy
from threading import Lock
from typing import Any

from app.modules.commercial_backfill.apply.audit_logger import AuditLogger
from app.modules.commercial_backfill.apply.constants import CHECKPOINT_SCHEMA_VERSION
from app.modules.commercial_backfill.apply.readiness import assert_planning_allowed

_lock = Lock()
_plan: dict[str, Any] | None = None
_checkpoints: list[dict[str, Any]] = []


class CheckpointManager:
    """Prepares ordered checkpoint slots for a future apply run."""

    @classmethod
    def prepare_plan(
        cls,
        *,
        tables: list[dict[str, Any]],
        batch_size: int,
        correlation_id: str | None = None,
    ) -> dict[str, Any]:
        assert_planning_allowed(operation="checkpoint.prepare")
        slots: list[dict[str, Any]] = []
        seq = 0
        for table in tables:
            rows = int(table.get("projected_rows") or table.get("to_fill") or 0)
            if rows <= 0 and not table.get("include_empty"):
                continue
            batches = max(1, (rows + batch_size - 1) // batch_size) if rows else 0
            for b in range(batches):
                seq += 1
                offset = b * batch_size
                limit = min(batch_size, max(0, rows - offset))
                slots.append(
                    {
                        "checkpoint_id": f"cp-{seq:05d}",
                        "sequence": seq,
                        "table_name": table["table_name"],
                        "batch_index": b,
                        "offset": offset,
                        "limit": limit,
                        "status": "planned",
                        "completed": False,
                        "checksum_before": None,
                        "checksum_after": None,
                    }
                )
        plan = {
            "schema_version": CHECKPOINT_SCHEMA_VERSION,
            "plan_id": str(uuid.uuid4()),
            "correlation_id": correlation_id or str(uuid.uuid4()),
            "batch_size": batch_size,
            "total_checkpoints": len(slots),
            "completed_checkpoints": 0,
            "status": "prepared",
            "persisted_to_db": False,
            "slots": slots,
            "created_at": datetime.datetime.now(datetime.UTC).isoformat(),
            "plan_checksum": hashlib.sha256(
                json.dumps(
                    [{"c": s["checkpoint_id"], "t": s["table_name"], "o": s["offset"], "l": s["limit"]} for s in slots],
                    sort_keys=True,
                    separators=(",", ":"),
                ).encode()
            ).hexdigest(),
        }
        with _lock:
            global _plan, _checkpoints
            _plan = deepcopy(plan)
            _checkpoints = deepcopy(slots)
        AuditLogger.log(
            action="checkpoint.plan_prepared",
            detail={"total": len(slots), "batch_size": batch_size},
            correlation_id=plan["correlation_id"],
        )
        return deepcopy(plan)

    @classmethod
    def show(cls) -> dict[str, Any]:
        with _lock:
            if _plan is None:
                return {"ready": False, "error": "No checkpoint plan; run prepare-apply first"}
            return {
                "ready": True,
                "persisted_to_db": False,
                "plan": deepcopy(_plan),
                "completed": sum(1 for s in _checkpoints if s.get("completed")),
                "total": len(_checkpoints),
            }

    @classmethod
    def mark_simulated(cls, checkpoint_id: str, *, checksum: str) -> dict[str, Any]:
        """Simulate completing a checkpoint without writing DB."""
        assert_planning_allowed(operation="checkpoint.simulate")
        with _lock:
            for s in _checkpoints:
                if s["checkpoint_id"] == checkpoint_id:
                    s["status"] = "simulated"
                    s["checksum_before"] = checksum
                    s["checksum_after"] = checksum  # no change in readiness
                    break
            else:
                return {"ok": False, "error": f"Unknown checkpoint {checkpoint_id}"}
            if _plan:
                _plan["slots"] = deepcopy(_checkpoints)
        return {"ok": True, "checkpoint_id": checkpoint_id, "written": False}

    @classmethod
    def clear(cls) -> None:
        with _lock:
            global _plan, _checkpoints
            _plan = None
            _checkpoints = []

    @classmethod
    def status(cls) -> dict[str, Any]:
        with _lock:
            return {
                "ready": _plan is not None,
                "persisted_to_db": False,
                "total_checkpoints": len(_checkpoints),
                "plan_id": _plan["plan_id"] if _plan else None,
            }
