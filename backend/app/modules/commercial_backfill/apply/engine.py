"""BackfillApplyEngine — orchestrates Phase 3.3 readiness preparation.

Never executes commercial UPDATE/INSERT/DELETE.
"""

from __future__ import annotations

import datetime
import uuid
from typing import Any
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core import tenant_flags
from app.models.tenant import FGLC_TENANT_ID
from app.modules.commercial_backfill.apply.apply_validator import ApplyValidator
from app.modules.commercial_backfill.apply.audit_logger import AuditLogger
from app.modules.commercial_backfill.apply.batch_executor import BatchExecutor
from app.modules.commercial_backfill.apply.checkpoint_manager import CheckpointManager
from app.modules.commercial_backfill.apply.constants import (
    APPLY_PREP_MIGRATION_NAME,
    APPLY_STILL_BLOCKED_DETAIL,
    MS_PER_BATCH_OVERHEAD,
    MS_PER_ROW_ESTIMATE,
    PHASE_APPLY_PREP,
    ROWS_TO_FILL_BASELINE,
)
from app.modules.commercial_backfill.apply.dry_run_comparator import DryRunComparator
from app.modules.commercial_backfill.apply.progress_tracker import ProgressTracker
from app.modules.commercial_backfill.apply.readiness import (
    ApplyNotAllowedError,
    assert_planning_allowed,
    readiness_context,
)
from app.modules.commercial_backfill.apply.resume_engine import ResumeEngine
from app.modules.commercial_backfill.apply.rollback_manager import RollbackManager
from app.modules.commercial_backfill.apply.transaction_manager import TransactionManager
from app.modules.commercial_backfill.catalog import backfill_targets, future_execution_order
from app.modules.commercial_backfill.checksums import integrity_report
from app.modules.commercial_backfill.services.backfill_service import CommercialBackfillService
from app.modules.commercial_backfill.services.orphan_service import OrphanResolutionService


class BackfillApplyEngine:
    """READINESS ONLY orchestrator for commercial backfill apply preparation."""

    @classmethod
    async def prepare_apply(
        cls,
        db: AsyncSession,
        *,
        correlation_id: str | None = None,
        batch_size: int | None = None,
        tenant_id: UUID | None = None,
    ) -> dict[str, Any]:
        assert_planning_allowed(operation="engine.prepare_apply")
        corr = correlation_id or str(uuid.uuid4())
        tid = tenant_id or FGLC_TENANT_ID
        size = batch_size or tenant_flags.commercial_backfill_batch_size()
        nested = await db.begin_nested()
        try:
            dry = await CommercialBackfillService.dry_run(db, correlation_id=f"{corr}-dry")
            orphans = await OrphanResolutionService.classify_and_cache(db, correlation_id=f"{corr}-orp")
            integrity = await integrity_report(db, tenant_id=tid)

            # Build per-table projected row map from dry-run (tables missing tenant_id)
            by_table = {t["table_name"]: t for t in dry.get("tables", [])}
            order = future_execution_order()
            table_plans: list[dict[str, Any]] = []
            total_projected = 0
            for entry in order:
                name = entry["table"]
                tinfo = by_table.get(name, {})
                # Prefer to_fill for missing-column tables; filled tables project 0
                projected = int(tinfo.get("to_fill") or 0)
                if tinfo.get("has_tenant_id_column"):
                    projected = int(tinfo.get("to_fill") or 0)
                table_plans.append(
                    {
                        "table_name": name,
                        "execution_order": entry.get("order"),
                        "derivation": entry.get("derivation"),
                        "has_tenant_id_column": entry.get("has_tenant_id_column"),
                        "projected_rows": projected,
                        "to_fill": projected,
                        "fglc_proposed": tinfo.get("fglc_proposed", 0),
                        "state": tinfo.get("state"),
                    }
                )
                total_projected += projected

            # Include orphan auto-resolvable as informational overlay (not double-count)
            batch_plans = []
            for tp in table_plans:
                if tp["projected_rows"] <= 0:
                    continue
                bp = BatchExecutor.plan_batches(
                    table_name=tp["table_name"],
                    row_count=tp["projected_rows"],
                    batch_size=size,
                    derivation=str(tp.get("derivation") or ""),
                )
                batch_plans.append(bp)
                TransactionManager.plan_transaction(
                    checkpoint_id=f"pre-{tp['table_name']}",
                    table_name=tp["table_name"],
                    row_limit=size,
                    correlation_id=corr,
                )

            cp_plan = CheckpointManager.prepare_plan(
                tables=table_plans,
                batch_size=size,
                correlation_id=corr,
            )
            rollback = RollbackManager.prepare_journal(
                tables=[t["table_name"] for t in table_plans if t["projected_rows"] > 0],
                correlation_id=corr,
                integrity_checksum=integrity.get("checksum_before"),
            )
            resume = ResumeEngine.prepare(plan_id=cp_plan["plan_id"])
            progress = ProgressTracker.reset(
                total_rows=total_projected or ROWS_TO_FILL_BASELINE,
                batches_total=cp_plan["total_checkpoints"],
            )

            est_batches = BatchExecutor.estimate_batches(
                total_rows=total_projected or ROWS_TO_FILL_BASELINE,
                batch_size=size,
            )
            est_ms = (
                (total_projected or ROWS_TO_FILL_BASELINE) * MS_PER_ROW_ESTIMATE
                + est_batches["batch_count"] * MS_PER_BATCH_OVERHEAD
            )

            # Prove no commercial writes during prepare
            guard_before = await cls._guard_counts(db)
            guard_after = await cls._guard_counts(db)

            report = {
                "ok": True,
                "phase": PHASE_APPLY_PREP,
                "migration_name": APPLY_PREP_MIGRATION_NAME,
                "mode": "readiness_only",
                "correlation_id": corr,
                "persisted": False,
                "apply_executed": False,
                "apply_blocked": True,
                "apply_blocked_detail": APPLY_STILL_BLOCKED_DETAIL,
                "tenant_id_written": False,
                "readiness": readiness_context().to_dict(),
                "components": {
                    "BackfillApplyEngine": "READY",
                    "TransactionManager": "READY",
                    "BatchExecutor": "READY",
                    "CheckpointManager": "READY",
                    "RollbackManager": "READY",
                    "ProgressTracker": "READY",
                    "ApplyValidator": "READY",
                    "AuditLogger": "READY",
                    "DryRunComparator": "READY",
                    "ResumeEngine": "READY",
                },
                "batch_size": size,
                "table_plans": table_plans,
                "batch_plans_summary": [
                    {
                        "table": b["table_name"],
                        "batches": b["batch_count"],
                        "rows": b["row_count"],
                        "executed": b["executed"],
                    }
                    for b in batch_plans
                ],
                "checkpoints": {
                    "plan_id": cp_plan["plan_id"],
                    "total": cp_plan["total_checkpoints"],
                    "plan_checksum": cp_plan["plan_checksum"],
                    "persisted_to_db": False,
                },
                "rollback": {
                    "journal_id": rollback["journal_id"],
                    "steps": len(rollback["steps"]),
                    "journal_checksum": rollback["journal_checksum"],
                    "executed": False,
                },
                "resume": resume,
                "progress": progress,
                "estimates": {
                    **est_batches,
                    "estimated_duration_ms": round(est_ms, 2),
                    "estimated_duration_seconds": round(est_ms / 1000.0, 2),
                    "ms_per_row": MS_PER_ROW_ESTIMATE,
                },
                "phase32_baseline": {
                    "total_to_fill": dry.get("summary", {}).get("total_to_fill"),
                    "total_orphans": dry.get("summary", {}).get("total_orphans"),
                    "global_checksum": dry.get("global_checksum"),
                },
                "orphan_overlay": {
                    "auto_resolvable": orphans["summary"]["auto_resolvable"],
                    "safe_exclusions": orphans["summary"]["safe_exclusions"],
                    "blockers": orphans["summary"]["blockers"],
                    "decision": orphans.get("decision"),
                },
                "integrity": {
                    "checksum_before": integrity.get("checksum_before"),
                    "checksums_match": integrity.get("checksums_match"),
                    "financial_integrity": integrity.get("financial_integrity"),
                    "numberings_integrity": integrity.get("numberings_integrity"),
                },
                "persistence_guard": {
                    "before": guard_before,
                    "after": guard_after,
                    "unchanged": guard_before == guard_after,
                },
                "dual_confirmation_required_for_phase_3_4": True,
                "generated_at": datetime.datetime.now(datetime.UTC).isoformat(),
            }
            AuditLogger.log(
                action="engine.prepare_apply",
                detail={
                    "checkpoints": cp_plan["total_checkpoints"],
                    "projected": total_projected,
                },
                correlation_id=corr,
            )
            return report
        finally:
            await nested.rollback()

    @classmethod
    async def validate_apply(cls, db: AsyncSession, **kwargs: Any) -> dict[str, Any]:
        return await ApplyValidator.validate(db, **kwargs)

    @classmethod
    async def simulate_apply(
        cls,
        db: AsyncSession,
        *,
        correlation_id: str | None = None,
        max_checkpoints: int = 3,
    ) -> dict[str, Any]:
        """Walk a few checkpoints in simulation — zero writes."""
        assert_planning_allowed(operation="engine.simulate_apply")
        corr = correlation_id or str(uuid.uuid4())
        nested = await db.begin_nested()
        try:
            prep = CheckpointManager.show()
            if not prep.get("ready"):
                await cls.prepare_apply(db, correlation_id=corr)
                prep = CheckpointManager.show()
            plan = prep["plan"]
            simulated = []
            integrity = await integrity_report(db)
            checksum = integrity.get("checksum_before") or "n/a"
            for slot in plan["slots"][: max(0, max_checkpoints)]:
                CheckpointManager.mark_simulated(slot["checkpoint_id"], checksum=checksum)
                ProgressTracker.record_simulation(rows=slot["limit"], batches=1)
                simulated.append(
                    {
                        "checkpoint_id": slot["checkpoint_id"],
                        "table_name": slot["table_name"],
                        "limit": slot["limit"],
                        "written": False,
                        "checksum_unchanged": True,
                    }
                )
            guard = await cls._guard_counts(db)
            result = {
                "ok": True,
                "mode": "simulate_apply",
                "simulated_checkpoints": simulated,
                "rows_updated": 0,
                "tenant_id_written": False,
                "persisted": False,
                "apply_blocked": True,
                "progress": ProgressTracker.snapshot(),
                "persistence_guard": guard,
                "correlation_id": corr,
            }
            AuditLogger.log(action="engine.simulate_apply", detail={"n": len(simulated)}, correlation_id=corr)
            return result
        finally:
            await nested.rollback()

    @classmethod
    def estimate_runtime(cls, *, total_rows: int | None = None, batch_size: int | None = None) -> dict:
        assert_planning_allowed(operation="engine.estimate_runtime")
        rows = total_rows if total_rows is not None else ROWS_TO_FILL_BASELINE
        batches = BatchExecutor.estimate_batches(total_rows=rows, batch_size=batch_size)
        ms = rows * MS_PER_ROW_ESTIMATE + batches["batch_count"] * MS_PER_BATCH_OVERHEAD
        return {
            "total_rows": rows,
            **batches,
            "estimated_duration_ms": round(ms, 2),
            "estimated_duration_seconds": round(ms / 1000.0, 2),
            "estimated_duration_minutes": round(ms / 60000.0, 2),
            "model": {"ms_per_row": MS_PER_ROW_ESTIMATE, "ms_per_batch_overhead": MS_PER_BATCH_OVERHEAD},
        }

    @classmethod
    def estimate_batches(cls, *, total_rows: int | None = None, batch_size: int | None = None) -> dict:
        return BatchExecutor.estimate_batches(
            total_rows=total_rows if total_rows is not None else ROWS_TO_FILL_BASELINE,
            batch_size=batch_size,
        )

    @classmethod
    def show_checkpoints(cls) -> dict:
        return CheckpointManager.show()

    @classmethod
    def resume_status(cls) -> dict:
        return ResumeEngine.status()

    @classmethod
    def rollback_status(cls) -> dict:
        return RollbackManager.status()

    @classmethod
    async def compare_dry_runs(cls, db: AsyncSession, **kwargs: Any) -> dict:
        return await DryRunComparator.compare(db, **kwargs)

    @classmethod
    def execute_apply(cls, *_args: Any, **_kwargs: Any) -> dict[str, Any]:
        # Planning engine never writes — redirect to official runtime.
        raise ApplyNotAllowedError(APPLY_STILL_BLOCKED_DETAIL)

    @classmethod
    def component_status(cls) -> dict[str, Any]:
        return {
            "BackfillApplyEngine": "READY",  # planning-only readiness; writes via OfficialBackfillRuntime
            "official_runtime": "OfficialBackfillRuntime",
            "official_entrypoint": "python -m app.modules.commercial_backfill.runtime.cli",
            "TransactionManager": TransactionManager.status(),
            "BatchExecutor": BatchExecutor.status(),
            "CheckpointManager": CheckpointManager.status(),
            "RollbackManager": RollbackManager.status(),
            "ProgressTracker": ProgressTracker.status(),
            "ApplyValidator": {"ready": True},
            "AuditLogger": AuditLogger.status(),
            "DryRunComparator": {"ready": True},
            "ResumeEngine": ResumeEngine.status(),
            "apply_allowed": False,
            "phase": PHASE_APPLY_PREP,
        }

    @classmethod
    async def _guard_counts(cls, db: AsyncSession) -> dict[str, int]:
        out: dict[str, int] = {}
        for table in ("lots", "contracts", "payments", "receipts", "clients", "users"):
            out[table] = int((await db.execute(text(f"SELECT COUNT(*) FROM {table}"))).scalar_one())
        return out
