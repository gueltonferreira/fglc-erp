"""Operational execution gates for the official production runtime."""

from __future__ import annotations

from typing import Any

from app.core import tenant_flags
from app.modules.commercial_backfill.apply.go_nogo_gate import GoNoGoGate
from app.modules.commercial_backfill.apply.readiness import ApplyNotAllowedError


class OperationalExecutionGate:
    """Fail-closed gate for production Apply / Rollback / Resume."""

    @classmethod
    def status(cls) -> dict[str, Any]:
        latest = GoNoGoGate.latest() or {}
        checks = [
            {
                "code": "backup_certified",
                "ok": tenant_flags.commercial_backfill_backup_certified(),
                "detail": "COMMERCIAL_BACKFILL_BACKUP_CERTIFIED",
            },
            {
                "code": "staging_window_approved",
                "ok": tenant_flags.commercial_backfill_staging_window_approved(),
                "detail": "COMMERCIAL_BACKFILL_STAGING_WINDOW_APPROVED",
            },
            {
                "code": "go_nogo_decision_go",
                "ok": latest.get("decision") == "GO",
                "detail": "Latest GO/NO-GO decision must be GO",
            },
            {
                "code": "allow_apply_flag",
                "ok": tenant_flags.commercial_backfill_allow_apply() is True,
                "detail": "COMMERCIAL_BACKFILL_ALLOW_APPLY must be true in the maintenance window",
            },
            {
                "code": "enforcement_off",
                "ok": tenant_flags.enforcement_mode() == "off",
                "detail": "TENANT_ENFORCEMENT must remain off during Apply",
            },
        ]
        failed = [c for c in checks if not c["ok"]]
        return {
            "ready": len(failed) == 0,
            "checks": checks,
            "failed": failed,
            "execution_allowed": len(failed) == 0,
            "runtime": "OfficialBackfillRuntime",
            "entrypoint": "python -m app.modules.commercial_backfill.runtime.cli",
        }

    @classmethod
    def assert_execution_allowed(cls, *, operation: str = "live_apply") -> None:
        st = cls.status()
        if st["execution_allowed"]:
            return
        failed_codes = [c["code"] for c in st["failed"]]
        raise ApplyNotAllowedError(
            f"Operation '{operation}' blocked by operational execution gate. "
            f"Failed checks: {failed_codes}. "
            "Certify backup + staging window, obtain GO, set "
            "COMMERCIAL_BACKFILL_ALLOW_APPLY=true only during the approved window."
        )
