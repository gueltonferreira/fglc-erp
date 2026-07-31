"""Transaction manager — plans savepoints/transactions; never commits writes."""

from __future__ import annotations

import datetime
import uuid
from copy import deepcopy
from threading import Lock
from typing import Any

from app.modules.commercial_backfill.apply.audit_logger import AuditLogger
from app.modules.commercial_backfill.apply.readiness import (
    ApplyNotAllowedError,
    assert_planning_allowed,
)

_lock = Lock()
_sessions: list[dict[str, Any]] = []


class TransactionManager:
    """Designs per-batch transaction boundaries for future apply."""

    @classmethod
    def plan_transaction(
        cls,
        *,
        checkpoint_id: str,
        table_name: str,
        row_limit: int,
        correlation_id: str | None = None,
    ) -> dict[str, Any]:
        assert_planning_allowed(operation="transaction.plan")
        plan = {
            "tx_id": str(uuid.uuid4()),
            "checkpoint_id": checkpoint_id,
            "table_name": table_name,
            "row_limit": row_limit,
            "isolation": "READ COMMITTED",
            "savepoint": f"sp_{checkpoint_id.replace('-', '_')}",
            "commit_allowed": False,
            "rollback_on_error": True,
            "status": "planned",
            "opened": False,
            "committed": False,
            "correlation_id": correlation_id,
            "created_at": datetime.datetime.now(datetime.UTC).isoformat(),
            "notes": "Phase 3.3: plan only — no BEGIN/COMMIT against commercial tables",
        }
        with _lock:
            _sessions.append(deepcopy(plan))
        AuditLogger.log(
            action="transaction.planned",
            detail={"tx_id": plan["tx_id"], "checkpoint_id": checkpoint_id},
            correlation_id=correlation_id,
        )
        return plan

    @classmethod
    def begin(cls, *_args: Any, **_kwargs: Any) -> dict[str, Any]:
        raise ApplyNotAllowedError("TransactionManager.begin blocked in Phase 3.3")

    @classmethod
    def commit(cls, *_args: Any, **_kwargs: Any) -> dict[str, Any]:
        raise ApplyNotAllowedError("TransactionManager.commit blocked in Phase 3.3")

    @classmethod
    def status(cls) -> dict[str, Any]:
        with _lock:
            return {
                "ready": True,
                "planned_transactions": len(_sessions),
                "any_committed": False,
                "commit_allowed": False,
            }

    @classmethod
    def clear(cls) -> None:
        with _lock:
            _sessions.clear()
