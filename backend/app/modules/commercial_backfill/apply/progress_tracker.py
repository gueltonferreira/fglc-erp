"""Progress tracker — in-memory metrics for readiness/simulate."""

from __future__ import annotations

import datetime
from copy import deepcopy
from threading import Lock
from typing import Any

from app.modules.commercial_backfill.apply.readiness import assert_planning_allowed

_lock = Lock()
_state: dict[str, Any] = {
    "ready": False,
    "total_rows": 0,
    "planned_rows": 0,
    "simulated_rows": 0,
    "updated_rows": 0,
    "failed_rows": 0,
    "batches_total": 0,
    "batches_simulated": 0,
    "percent": 0.0,
    "started_at": None,
    "updated_at": None,
}


class ProgressTracker:
    @classmethod
    def reset(cls, *, total_rows: int, batches_total: int) -> dict[str, Any]:
        assert_planning_allowed(operation="progress.reset")
        with _lock:
            _state.update(
                {
                    "ready": True,
                    "total_rows": total_rows,
                    "planned_rows": total_rows,
                    "simulated_rows": 0,
                    "updated_rows": 0,
                    "failed_rows": 0,
                    "batches_total": batches_total,
                    "batches_simulated": 0,
                    "percent": 0.0,
                    "started_at": datetime.datetime.now(datetime.UTC).isoformat(),
                    "updated_at": datetime.datetime.now(datetime.UTC).isoformat(),
                }
            )
            return deepcopy(_state)

    @classmethod
    def record_simulation(cls, *, rows: int, batches: int = 1) -> dict[str, Any]:
        assert_planning_allowed(operation="progress.simulate")
        with _lock:
            _state["simulated_rows"] += rows
            _state["batches_simulated"] += batches
            total = max(1, _state["total_rows"])
            _state["percent"] = round(min(100.0, 100.0 * _state["simulated_rows"] / total), 2)
            _state["updated_at"] = datetime.datetime.now(datetime.UTC).isoformat()
            # updated_rows stays 0 — readiness only
            return deepcopy(_state)

    @classmethod
    def snapshot(cls) -> dict[str, Any]:
        with _lock:
            snap = deepcopy(_state)
            snap["writes_performed"] = False
            snap["updated_rows"] = 0
            return snap

    @classmethod
    def status(cls) -> dict[str, Any]:
        return cls.snapshot()
