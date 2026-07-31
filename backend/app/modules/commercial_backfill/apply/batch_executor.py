"""Batch executor — plans batches; never executes UPDATE."""

from __future__ import annotations

from typing import Any

from app.core import tenant_flags
from app.modules.commercial_backfill.apply.audit_logger import AuditLogger
from app.modules.commercial_backfill.apply.constants import (
    MS_PER_BATCH_OVERHEAD,
    MS_PER_ROW_ESTIMATE,
)
from app.modules.commercial_backfill.apply.readiness import (
    ApplyNotAllowedError,
    assert_planning_allowed,
)


class BatchExecutor:
    """Builds batch plans for future apply. execute() is permanently blocked in 3.3."""

    @classmethod
    def plan_batches(
        cls,
        *,
        table_name: str,
        row_count: int,
        batch_size: int | None = None,
        derivation: str = "planned",
    ) -> dict[str, Any]:
        assert_planning_allowed(operation="batch.plan")
        size = batch_size or tenant_flags.commercial_backfill_batch_size()
        size = max(1, min(int(size), 5000))
        rows = max(0, int(row_count))
        n_batches = (rows + size - 1) // size if rows else 0
        batches = []
        for i in range(n_batches):
            offset = i * size
            limit = min(size, rows - offset)
            batches.append(
                {
                    "batch_index": i,
                    "table_name": table_name,
                    "offset": offset,
                    "limit": limit,
                    "derivation": derivation,
                    "sql_template": (
                        f"-- READINESS ONLY — NOT EXECUTED\n"
                        f"-- FUTURE UPDATE {table_name} SET tenant_id = :tid "
                        f"WHERE id = ANY(:id_batch) /* offset={offset} limit={limit} */"
                    ),
                    "would_execute": False,
                }
            )
        est_ms = rows * MS_PER_ROW_ESTIMATE + n_batches * MS_PER_BATCH_OVERHEAD
        plan = {
            "table_name": table_name,
            "row_count": rows,
            "batch_size": size,
            "batch_count": n_batches,
            "batches": batches,
            "estimated_duration_ms": round(est_ms, 2),
            "executed": False,
            "rows_updated": 0,
        }
        AuditLogger.log(
            action="batch.plan",
            detail={"table": table_name, "batches": n_batches, "rows": rows},
        )
        return plan

    @classmethod
    def estimate_batches(cls, *, total_rows: int, batch_size: int | None = None) -> dict[str, Any]:
        assert_planning_allowed(operation="batch.estimate")
        size = batch_size or tenant_flags.commercial_backfill_batch_size()
        size = max(1, min(int(size), 5000))
        n = (max(0, total_rows) + size - 1) // size if total_rows else 0
        return {
            "total_rows": total_rows,
            "batch_size": size,
            "batch_count": n,
            "avg_rows_per_batch": round(total_rows / n, 2) if n else 0,
        }

    @classmethod
    def execute_batch(cls, *_args: Any, **_kwargs: Any) -> dict[str, Any]:
        raise ApplyNotAllowedError(
            "BatchExecutor.execute_batch is blocked in Phase 3.3 (READINESS ONLY)"
        )

    @classmethod
    def status(cls) -> dict[str, Any]:
        return {
            "ready": True,
            "executes_updates": False,
            "default_batch_size": tenant_flags.commercial_backfill_batch_size(),
        }
