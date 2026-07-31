"""Resume engine — tracks resume cursor for future apply (no writes)."""

from __future__ import annotations

from copy import deepcopy
from threading import Lock
from typing import Any

from app.modules.commercial_backfill.apply.checkpoint_manager import CheckpointManager
from app.modules.commercial_backfill.apply.readiness import (
    ApplyNotAllowedError,
    assert_planning_allowed,
)

_lock = Lock()
_cursor: dict[str, Any] | None = None


class ResumeEngine:
    """Prepares resume-from-checkpoint metadata. resume_apply() blocked in 3.3."""

    @classmethod
    def prepare(cls, *, plan_id: str | None = None) -> dict[str, Any]:
        assert_planning_allowed(operation="resume.prepare")
        cp = CheckpointManager.show()
        if not cp.get("ready"):
            return {"ready": False, "error": "Checkpoint plan required before resume prep"}
        plan = cp["plan"]
        first_pending = next(
            (s for s in plan["slots"] if s.get("status") == "planned"),
            None,
        )
        cursor = {
            "ready": True,
            "plan_id": plan_id or plan["plan_id"],
            "resume_from_checkpoint": first_pending["checkpoint_id"] if first_pending else None,
            "resume_table": first_pending["table_name"] if first_pending else None,
            "resume_offset": first_pending["offset"] if first_pending else 0,
            "completed_checkpoints": cp["completed"],
            "remaining_checkpoints": cp["total"] - cp["completed"],
            "can_resume_in_phase_3_3": False,
            "persisted_to_db": False,
            "notes": "Resume execution deferred to Phase 3.4",
        }
        with _lock:
            global _cursor
            _cursor = deepcopy(cursor)
        return deepcopy(cursor)

    @classmethod
    def status(cls) -> dict[str, Any]:
        with _lock:
            if _cursor is None:
                return {"ready": False, "error": "Resume cursor not prepared"}
            return deepcopy(_cursor)

    @classmethod
    def resume_apply(cls, *_args: Any, **_kwargs: Any) -> dict[str, Any]:
        raise ApplyNotAllowedError("ResumeEngine.resume_apply blocked in Phase 3.3")

    @classmethod
    def clear(cls) -> None:
        with _lock:
            global _cursor
            _cursor = None
