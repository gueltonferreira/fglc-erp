"""In-process audit logger for apply preparation (no DB persistence)."""

from __future__ import annotations

import datetime
import uuid
from copy import deepcopy
from threading import Lock
from typing import Any

_lock = Lock()
_events: list[dict[str, Any]] = []
_MAX = 5000


class AuditLogger:
    """Records readiness/simulate events. Never writes to audit_logs table."""

    @classmethod
    def log(
        cls,
        *,
        action: str,
        detail: dict[str, Any] | None = None,
        correlation_id: str | None = None,
        level: str = "info",
    ) -> dict[str, Any]:
        event = {
            "id": str(uuid.uuid4()),
            "action": action,
            "level": level,
            "detail": detail or {},
            "correlation_id": correlation_id,
            "persisted_to_db": False,
            "at": datetime.datetime.now(datetime.UTC).isoformat(),
        }
        with _lock:
            _events.append(event)
            while len(_events) > _MAX:
                _events.pop(0)
        return event

    @classmethod
    def list_events(cls, *, limit: int = 100) -> list[dict[str, Any]]:
        with _lock:
            return deepcopy(_events[-limit:])

    @classmethod
    def clear(cls) -> None:
        with _lock:
            _events.clear()

    @classmethod
    def status(cls) -> dict[str, Any]:
        with _lock:
            return {
                "ready": True,
                "persists_to_database": False,
                "event_count": len(_events),
                "last_action": _events[-1]["action"] if _events else None,
            }
