"""Rollback manager — prepares rollback journal; never reverts commercial data."""

from __future__ import annotations

import datetime
import hashlib
import json
import uuid
from copy import deepcopy
from threading import Lock
from typing import Any

from app.modules.commercial_backfill.apply.audit_logger import AuditLogger
from app.modules.commercial_backfill.apply.constants import ROLLBACK_JOURNAL_SCHEMA_VERSION
from app.modules.commercial_backfill.apply.readiness import (
    ApplyNotAllowedError,
    assert_planning_allowed,
)

_lock = Lock()
_journal: dict[str, Any] | None = None


class RollbackManager:
    """Documents how a future apply would reverse tenant_id fills."""

    @classmethod
    def prepare_journal(
        cls,
        *,
        tables: list[str],
        correlation_id: str | None = None,
        integrity_checksum: str | None = None,
    ) -> dict[str, Any]:
        assert_planning_allowed(operation="rollback.prepare")
        steps = []
        for i, table in enumerate(tables, start=1):
            steps.append(
                {
                    "step": i,
                    "table_name": table,
                    "action": "SET tenant_id = NULL WHERE tenant_id = :fglc AND backfill_batch_id = :run",
                    "note": (
                        "Only rows stamped by the apply run would be cleared. "
                        "Pre-existing tenant_id values remain untouched."
                    ),
                    "executed": False,
                }
            )
        journal = {
            "schema_version": ROLLBACK_JOURNAL_SCHEMA_VERSION,
            "journal_id": str(uuid.uuid4()),
            "correlation_id": correlation_id or str(uuid.uuid4()),
            "status": "prepared",
            "reversible": True,
            "executed": False,
            "integrity_checksum_at_prepare": integrity_checksum,
            "steps": steps,
            "strategy": (
                "1) Stop apply\n"
                "2) Rollback open transaction\n"
                "3) Reverse completed batches newest→oldest using journal\n"
                "4) Re-run integrity checksum; must match pre-apply\n"
                "5) Keep TENANT_ENFORCEMENT=off"
            ),
            "created_at": datetime.datetime.now(datetime.UTC).isoformat(),
            "persisted_to_db": False,
            "journal_checksum": hashlib.sha256(
                json.dumps(steps, sort_keys=True, separators=(",", ":")).encode()
            ).hexdigest(),
        }
        with _lock:
            global _journal
            _journal = deepcopy(journal)
        AuditLogger.log(
            action="rollback.journal_prepared",
            detail={"steps": len(steps)},
            correlation_id=journal["correlation_id"],
        )
        return deepcopy(journal)

    @classmethod
    def execute_rollback(cls, *_args: Any, **_kwargs: Any) -> dict[str, Any]:
        raise ApplyNotAllowedError("RollbackManager.execute_rollback blocked — nothing applied yet")

    @classmethod
    def status(cls) -> dict[str, Any]:
        with _lock:
            if _journal is None:
                return {"ready": False, "error": "No rollback journal; run prepare-apply"}
            return {
                "ready": True,
                "executed": False,
                "journal_id": _journal["journal_id"],
                "steps": len(_journal["steps"]),
                "reversible": True,
                "persisted_to_db": False,
                "journal_checksum": _journal["journal_checksum"],
            }

    @classmethod
    def clear(cls) -> None:
        with _lock:
            global _journal
            _journal = None
