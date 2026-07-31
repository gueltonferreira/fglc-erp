"""Dry-run comparator — compares two readiness snapshots (no writes)."""

from __future__ import annotations

from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.commercial_backfill.apply.audit_logger import AuditLogger
from app.modules.commercial_backfill.apply.readiness import assert_planning_allowed
from app.modules.commercial_backfill.services.backfill_service import CommercialBackfillService
from app.modules.commercial_backfill import report_cache


class DryRunComparator:
    """Runs two dry-runs (or uses cache) and diffs checksums / counts."""

    @classmethod
    async def compare(cls, db: AsyncSession, *, correlation_id: str | None = None) -> dict[str, Any]:
        assert_planning_allowed(operation="dry_run.compare")
        left = await CommercialBackfillService.dry_run(db, correlation_id=f"{correlation_id}-L")
        right = await CommercialBackfillService.dry_run(db, correlation_id=f"{correlation_id}-R")
        diff = report_cache.diff_reports(left, right)
        # Also surface integrity equality (projected == before within each)
        result = {
            "comparable": True,
            "checksum_match": left.get("global_checksum") == right.get("global_checksum"),
            "left_checksum": left.get("global_checksum"),
            "right_checksum": right.get("global_checksum"),
            "left_to_fill": left.get("summary", {}).get("total_to_fill"),
            "right_to_fill": right.get("summary", {}).get("total_to_fill"),
            "left_orphans": left.get("summary", {}).get("total_orphans"),
            "right_orphans": right.get("summary", {}).get("total_orphans"),
            "integrity_left": left.get("integrity", {}).get("checksum_before"),
            "integrity_right": right.get("integrity", {}).get("checksum_before"),
            "table_diff": diff,
            "persisted": False,
            "writes": False,
        }
        AuditLogger.log(
            action="dry_run.compare",
            detail={"checksum_match": result["checksum_match"]},
            correlation_id=correlation_id,
        )
        return result
