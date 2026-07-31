"""Durable checkpoint / resume cursor for the official runtime (file-backed)."""

from __future__ import annotations

import datetime
import json
from copy import deepcopy
from pathlib import Path
from threading import Lock
from typing import Any

from app.modules.commercial_backfill.runtime.apply_sql import APPLY_STEPS

CHECKPOINT_DIR = Path(__file__).resolve().parents[4] / "uploads" / "commercial_backfill_runtime"
CHECKPOINT_FILE = CHECKPOINT_DIR / "checkpoint.json"

_lock = Lock()


class RuntimeCheckpointStore:
    """Single checkpoint store shared by Apply / Resume / Rollback of this runtime."""

    @classmethod
    def path(cls) -> Path:
        return CHECKPOINT_FILE

    @classmethod
    def clear(cls) -> None:
        with _lock:
            if CHECKPOINT_FILE.exists():
                CHECKPOINT_FILE.unlink()

    @classmethod
    def load(cls) -> dict[str, Any]:
        with _lock:
            if not CHECKPOINT_FILE.exists():
                return {
                    "ready": True,
                    "state": "idle",
                    "next_step_index": 0,
                    "completed_steps": [],
                    "total_steps": len(APPLY_STEPS),
                    "confirmed": False,
                    "mode": None,
                    "database": None,
                }
            return json.loads(CHECKPOINT_FILE.read_text())

    @classmethod
    def save(cls, payload: dict[str, Any]) -> dict[str, Any]:
        with _lock:
            CHECKPOINT_DIR.mkdir(parents=True, exist_ok=True)
            data = deepcopy(payload)
            data["updated_at"] = datetime.datetime.now(datetime.UTC).isoformat()
            data["total_steps"] = len(APPLY_STEPS)
            data["ready"] = True
            CHECKPOINT_FILE.write_text(json.dumps(data, indent=2, default=str))
            return deepcopy(data)

    @classmethod
    def mark_step_complete(cls, index: int, *, table: str) -> dict[str, Any]:
        cur = cls.load()
        done = list(cur.get("completed_steps") or [])
        done.append({"index": index, "table": table})
        cur["completed_steps"] = done
        cur["next_step_index"] = index + 1
        cur["state"] = "running" if index + 1 < len(APPLY_STEPS) else "completed"
        return cls.save(cur)

    @classmethod
    def status(cls) -> dict[str, Any]:
        cur = cls.load()
        return {
            "ready": True,
            "component": "RuntimeCheckpointStore",
            "path": str(CHECKPOINT_FILE),
            "state": cur.get("state", "idle"),
            "next_step_index": cur.get("next_step_index", 0),
            "completed": len(cur.get("completed_steps") or []),
            "total_steps": len(APPLY_STEPS),
            "confirmed": bool(cur.get("confirmed")),
            "mode": cur.get("mode"),
            "database": cur.get("database"),
            "paused": cur.get("state") == "paused",
        }
