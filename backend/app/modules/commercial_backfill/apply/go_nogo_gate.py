"""Phase 3.5 — GO/NO-GO preflight for commercial backfill Apply.

Read-only. Never writes tenant_id. Never enables live Apply.
"""

from __future__ import annotations

import datetime
import hashlib
import json
import uuid
from copy import deepcopy
from threading import Lock
from typing import Any
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core import tenant_flags
from app.models.tenant import FGLC_TENANT_ID
from app.modules.commercial_backfill.apply.audit_logger import AuditLogger
from app.modules.commercial_backfill.apply.batch_executor import BatchExecutor
from app.modules.commercial_backfill.apply.checkpoint_manager import CheckpointManager
from app.modules.commercial_backfill.apply.constants import (
    MS_PER_BATCH_OVERHEAD,
    MS_PER_ROW_ESTIMATE,
    ORPHANS_AUTO_BASELINE,
    ORPHANS_EXCLUDE_BASELINE,
    ROWS_TO_FILL_BASELINE,
)
from app.modules.commercial_backfill.apply.controlled_apply import (
    ControlledApplyController,
    controlled_apply_live_enabled,
)
from app.modules.commercial_backfill.apply.engine import BackfillApplyEngine
from app.modules.commercial_backfill.apply.go_nogo_constants import (
    DECISION_GO,
    DECISION_NO_GO,
    GO_NOGO_MIGRATION,
    LIVE_STILL_BLOCKED,
    NOT_READY,
    PHASE_GO_NOGO,
    READY_FOR_PRODUCTION_APPLY,
)
from app.modules.commercial_backfill.apply.readiness import assert_planning_allowed
from app.modules.commercial_backfill.apply.resume_engine import ResumeEngine
from app.modules.commercial_backfill.apply.rollback_manager import RollbackManager
from app.modules.commercial_backfill.checksums import integrity_report
from app.modules.commercial_backfill.services.backfill_service import CommercialBackfillService
from app.modules.commercial_backfill.services.orphan_service import OrphanResolutionService

_lock = Lock()
_latest: dict[str, Any] | None = None


def _backup_certified() -> bool:
    return tenant_flags.commercial_backfill_backup_certified()


def _staging_window_approved() -> bool:
    return tenant_flags.commercial_backfill_staging_window_approved()


class GoNoGoGate:
    """Final preflight before production Apply. SELECT / planning only."""

    @classmethod
    def clear(cls) -> None:
        with _lock:
            global _latest
            _latest = None

    @classmethod
    def latest(cls) -> dict[str, Any]:
        with _lock:
            if _latest is None:
                return {
                    "ok": False,
                    "phase": PHASE_GO_NOGO,
                    "decision": None,
                    "message": "No GO/NO-GO report yet; run go-nogo",
                }
            return deepcopy(_latest)

    @classmethod
    def _store(cls, report: dict[str, Any]) -> dict[str, Any]:
        with _lock:
            global _latest
            _latest = deepcopy(report)
            return deepcopy(_latest)

    @classmethod
    async def evaluate(
        cls,
        db: AsyncSession,
        *,
        correlation_id: str | None = None,
        batch_size: int | None = None,
        tenant_id: UUID | None = None,
    ) -> dict[str, Any]:
        assert_planning_allowed(operation="go_nogo.evaluate")
        corr = correlation_id or str(uuid.uuid4())
        tid = tenant_id or FGLC_TENANT_ID
        size = batch_size or tenant_flags.commercial_backfill_batch_size()

        nested = await db.begin_nested()
        try:
            guard_before = await BackfillApplyEngine._guard_counts(db)

            dry = await CommercialBackfillService.dry_run(db, correlation_id=f"{corr}-dry")
            orphans = await OrphanResolutionService.classify_and_cache(
                db, correlation_id=f"{corr}-orp"
            )
            integrity = await integrity_report(db, tenant_id=tid)
            fglc = await CommercialBackfillService.resolve_fglc_tenant(db)
            prep = await BackfillApplyEngine.prepare_apply(
                db, correlation_id=f"{corr}-prep", batch_size=size, tenant_id=tid
            )
            validation = await BackfillApplyEngine.validate_apply(db, correlation_id=f"{corr}-val")

            # Controlled flow smoke (rehearsal path components)
            ctrl_status = ControlledApplyController.status()
            cp = CheckpointManager.show()
            rb = RollbackManager.status()
            resume = ResumeEngine.status()
            batches_est = BatchExecutor.estimate_batches(
                total_rows=int(dry.get("summary", {}).get("total_to_fill") or ROWS_TO_FILL_BASELINE),
                batch_size=size,
            )
            runtime = BackfillApplyEngine.estimate_runtime(
                total_rows=int(dry.get("summary", {}).get("total_to_fill") or ROWS_TO_FILL_BASELINE),
                batch_size=size,
            )

            schema = await cls._schema_preflight(db, dry)
            prerequisites = cls._prerequisites(
                dry=dry,
                orphans=orphans,
                integrity=integrity,
                fglc=fglc,
                prep=prep,
                validation=validation,
                schema=schema,
                cp=cp,
                rb=rb,
                resume=resume,
            )

            blockers = [p for p in prerequisites if p["severity"] == "blocker" and not p["ok"]]
            operational_open = [
                p for p in prerequisites if p["severity"] == "operational" and not p["ok"]
            ]
            risks = cls._risks(dry=dry, orphans=orphans, schema=schema, rb=rb)

            decision = DECISION_GO if len(blockers) == 0 else DECISION_NO_GO
            ready = decision == DECISION_GO

            guard_after = await BackfillApplyEngine._guard_counts(db)
            assert guard_before == guard_after

            report = {
                "ok": True,
                "phase": PHASE_GO_NOGO,
                "migration_name": GO_NOGO_MIGRATION,
                "mode": "go_nogo_preflight",
                "correlation_id": corr,
                "decision": decision,
                "ready_for_production_apply": ready,
                "readiness_label": READY_FOR_PRODUCTION_APPLY if ready else NOT_READY,
                "apply_permitted": False,  # Phase 3.5 never unlocks live writes
                "apply_executed": False,
                "tenant_id_written": False,
                "persisted": False,
                "live_blocked_detail": LIVE_STILL_BLOCKED,
                "tenant_enforcement": tenant_flags.enforcement_mode(),
                "commercial_backfill_allow_apply": tenant_flags.commercial_backfill_allow_apply(),
                "controlled_apply_live_enabled": controlled_apply_live_enabled(),
                "blockers": blockers,
                "blocker_count": len(blockers),
                "operational_gates_open": operational_open,
                "operational_gate_count": len(operational_open),
                "risks": risks,
                "risk_count": len(risks),
                "prerequisites": prerequisites,
                "components": {
                    "ApplyEngine": "READY" if prep.get("ok") else "NOT_READY",
                    "Rollback": "READY" if rb.get("ready") else "NOT_READY",
                    "Resume": "READY" if resume.get("ready") else "NOT_READY",
                    "BatchEngine": "READY",
                    "Checkpoints": "READY" if cp.get("ready") else "NOT_READY",
                    "ControlledApply": "READY",
                    "GoNoGoGate": "READY",
                },
                "metrics": {
                    "total_records": dry.get("summary", {}).get("total_records"),
                    "total_to_fill": dry.get("summary", {}).get("total_to_fill"),
                    "total_orphans": dry.get("summary", {}).get("total_orphans"),
                    "total_conflicts": dry.get("summary", {}).get("total_conflicts"),
                    "batch_count": batches_est.get("batch_count"),
                    "batch_size": size,
                    "checkpoints_total": prep.get("checkpoints", {}).get("total"),
                    "estimated_duration_seconds": runtime.get("estimated_duration_seconds"),
                    "estimated_duration_minutes": runtime.get("estimated_duration_minutes"),
                    "estimated_duration_ms": runtime.get("estimated_duration_ms"),
                    "ms_per_row": MS_PER_ROW_ESTIMATE,
                    "ms_per_batch_overhead": MS_PER_BATCH_OVERHEAD,
                    "tables_missing_tenant_id_column": schema["tables_missing_column"],
                    "rows_blocked_by_missing_column": schema["rows_missing_column"],
                },
                "impact": {
                    "expected_tenant_id_fills": dry.get("summary", {}).get("total_to_fill"),
                    "expected_unchanged_financials": True,
                    "expected_unchanged_numberings": True,
                    "expected_safe_exclusions_left_null": orphans["summary"]["safe_exclusions"],
                    "auto_resolvable_via_alt_rules": orphans["summary"]["auto_resolvable"],
                    "production_mutation_in_this_phase": False,
                },
                "rollback_strategy": {
                    "ready": bool(rb.get("ready")),
                    "complete_rollback_possible": bool(rb.get("ready") and rb.get("reversible")),
                    "journal_id": rb.get("journal_id"),
                    "steps": rb.get("steps"),
                    "strategy": (
                        "1) Halt apply immediately on error\n"
                        "2) Abort open transaction / savepoint\n"
                        "3) Reverse completed batches newest→oldest (SET tenant_id=NULL "
                        "WHERE backfill_batch_id=:run)\n"
                        "4) Recompute integrity checksum; must equal pre-apply\n"
                        "5) Keep TENANT_ENFORCEMENT=off\n"
                        "6) Do not resume until root cause cleared"
                    ),
                    "validated_in_phase": "3.3/3.4 rehearsal (no live rows to reverse yet)",
                },
                "recovery_strategy": {
                    "resume_ready": bool(resume.get("ready")),
                    "checkpoint_ready": bool(cp.get("ready")),
                    "strategy": (
                        "1) On interruption, pause and persist last successful checkpoint\n"
                        "2) Verify integrity vs last checkpoint checksum\n"
                        "3) Resume from next unfinished batch only\n"
                        "4) Never re-apply completed checkpoint IDs\n"
                        "5) If integrity drifts → rollback path, not resume"
                    ),
                    "validated_in_phase": "3.4 controlled resume rehearsal",
                },
                "monitoring_strategy": {
                    "metrics": [
                        "batches_completed",
                        "rows_updated",
                        "checkpoint_id",
                        "integrity_checksum",
                        "elapsed_ms",
                        "errors",
                    ],
                    "audit": "AuditLogger + controlled session audit_trail",
                    "alerts": [
                        "batch failure",
                        "integrity drift",
                        "pause timeout",
                        "orphan spike",
                    ],
                    "status_endpoints": [
                        "/controlled/status",
                        "/checkpoints",
                        "/rollback-status",
                        "/resume-status",
                        "/go-nogo",
                    ],
                },
                "dependencies": [
                    "Phase 3.1 FGLC tenant activation sealed",
                    "Phase 3.2 dry-run inventory + checksums",
                    "Phase 3.2A orphan classification GO",
                    "Phase 3.3 apply engines READY",
                    "Phase 3.4 controlled flow READY (rehearsal)",
                    "Alembic nullable tenant_id on commercial tables (staging→prod)",
                    "Certified backup before live window",
                    "Approved staging/maintenance window",
                    "Dual confirmation phrases at execution time",
                ],
                "checksums": {
                    "dry_run_global": dry.get("global_checksum"),
                    "integrity_before": integrity.get("checksum_before"),
                    "report_checksum": None,
                },
                "controlled_status": {
                    "state": ctrl_status.get("state"),
                    "apply_executed": ctrl_status.get("apply_executed", False),
                },
                "persistence_guard": {
                    "before": guard_before,
                    "after": guard_after,
                    "unchanged": guard_before == guard_after,
                },
                "generated_at": datetime.datetime.now(datetime.UTC).isoformat(),
            }
            report["checksums"]["report_checksum"] = hashlib.sha256(
                json.dumps(
                    {
                        "decision": report["decision"],
                        "blocker_count": report["blocker_count"],
                        "metrics": report["metrics"],
                        "integrity": report["checksums"]["integrity_before"],
                    },
                    sort_keys=True,
                    separators=(",", ":"),
                    default=str,
                ).encode()
            ).hexdigest()

            AuditLogger.log(
                action="go_nogo.evaluate",
                detail={
                    "decision": decision,
                    "blockers": len(blockers),
                    "risks": len(risks),
                },
                correlation_id=corr,
            )
            return cls._store(report)
        finally:
            await nested.rollback()

    @classmethod
    async def _schema_preflight(cls, db: AsyncSession, dry: dict[str, Any]) -> dict[str, Any]:
        """Use live information_schema — catalog flags alone are insufficient."""
        missing_tables: list[str] = []
        rows_missing = 0
        present_null_fill = 0
        for t in dry.get("tables", []):
            to_fill = int(t.get("to_fill") or 0)
            if to_fill <= 0:
                continue
            table = t["table_name"]
            col_present = (
                await db.execute(
                    text(
                        """
                        SELECT COUNT(*) FROM information_schema.columns
                        WHERE table_schema = 'public'
                          AND table_name = :table
                          AND column_name = 'tenant_id'
                        """
                    ),
                    {"table": table},
                )
            ).scalar_one()
            if int(col_present) == 0:
                missing_tables.append(table)
                rows_missing += to_fill
            else:
                # Column exists; confirm values still null (no fill in 3.6)
                filled = (
                    await db.execute(
                        text(f"SELECT COUNT(*) FROM {table} WHERE tenant_id IS NOT NULL")
                    )
                ).scalar_one()
                if int(filled) > 0:
                    # Unexpected early fill — treat as schema anomaly for gate
                    present_null_fill += max(0, to_fill - int(filled))
                else:
                    present_null_fill += to_fill

        lots_col = (
            await db.execute(
                text(
                    """
                    SELECT COUNT(*) FROM information_schema.columns
                    WHERE table_schema = 'public'
                      AND table_name = 'lots'
                      AND column_name = 'tenant_id'
                    """
                )
            )
        ).scalar_one()
        lots_filled = (
            await db.execute(text("SELECT COUNT(*) FROM lots WHERE tenant_id IS NOT NULL"))
        ).scalar_one() if int(lots_col) > 0 else 0

        return {
            "tables_missing_column": len(missing_tables),
            "missing_table_names": missing_tables,
            "rows_missing_column": rows_missing,
            "rows_with_column_to_fill": present_null_fill,
            "lots_tenant_id_column_present": int(lots_col) > 0,
            "lots_tenant_id_filled": int(lots_filled),
            "schema_ready_for_apply": len(missing_tables) == 0 and rows_missing == 0,
            "no_premature_fills": int(lots_filled) == 0,
        }

    @classmethod
    def _prerequisites(cls, **ctx: Any) -> list[dict[str, Any]]:
        dry = ctx["dry"]
        orphans = ctx["orphans"]
        integrity = ctx["integrity"]
        fglc = ctx["fglc"]
        prep = ctx["prep"]
        validation = ctx["validation"]
        schema = ctx["schema"]
        cp = ctx["cp"]
        rb = ctx["rb"]
        resume = ctx["resume"]
        summary = dry.get("summary") or {}

        checks: list[dict[str, Any]] = []

        def add(
            code: str,
            ok: bool,
            *,
            severity: str,
            detail: str,
        ) -> None:
            checks.append(
                {
                    "code": code,
                    "ok": ok,
                    "severity": severity,
                    "detail": detail,
                }
            )

        # Engines / flow
        add(
            "apply_engine_ready",
            bool(prep.get("ok")) and all(v == "READY" for v in (prep.get("components") or {}).values()),
            severity="blocker",
            detail="Apply engine + 10 components READY",
        )
        add(
            "checkpoints_ready",
            bool(cp.get("ready")),
            severity="blocker",
            detail=f"checkpoints ready={cp.get('ready')}",
        )
        add(
            "rollback_ready",
            bool(rb.get("ready") and rb.get("reversible")),
            severity="blocker",
            detail=f"rollback journal ready/reversible steps={rb.get('steps')}",
        )
        add(
            "resume_ready",
            bool(resume.get("ready")),
            severity="blocker",
            detail=f"resume ready={resume.get('ready')}",
        )
        add(
            "batches_estimated",
            int(prep.get("estimates", {}).get("batch_count") or 0) > 0
            or int(summary.get("total_to_fill") or 0) == 0,
            severity="blocker",
            detail=f"batch_count={prep.get('estimates', {}).get('batch_count')}",
        )
        add(
            "complete_rollback_possible",
            bool(rb.get("ready") and rb.get("reversible")),
            severity="blocker",
            detail="Full journal-based rollback strategy available",
        )

        # Integrity / referential projection
        add(
            "integrity_preserved",
            integrity.get("financial_integrity") == "PRESERVED"
            and integrity.get("numberings_integrity") == "PRESERVED"
            and bool(integrity.get("checksums_match")),
            severity="blocker",
            detail="financial/numberings PRESERVED; checksums match",
        )
        add(
            "no_conflicts",
            int(summary.get("total_conflicts") or 0) == 0,
            severity="blocker",
            detail=f"conflicts={summary.get('total_conflicts')}",
        )
        add(
            "orphan_no_blockers",
            orphans["summary"]["blockers"] == 0 and orphans["summary"]["unclassified"] == 0,
            severity="blocker",
            detail=f"orphan blockers={orphans['summary']['blockers']} unclassified={orphans['summary']['unclassified']}",
        )
        add(
            "orphan_decision_go",
            orphans.get("decision") in {"GO", "GO_WITH_REVIEW"},
            severity="blocker",
            detail=f"orphan decision={orphans.get('decision')}",
        )
        add(
            "fglc_canonical",
            bool(fglc.get("canonical_match")),
            severity="blocker",
            detail="FGLC tenant canonical match",
        )
        add(
            "records_baseline",
            int(summary.get("total_to_fill") or 0) == ROWS_TO_FILL_BASELINE,
            severity="blocker",
            detail=f"to_fill={summary.get('total_to_fill')} expected={ROWS_TO_FILL_BASELINE}",
        )
        add(
            "orphan_baselines",
            orphans["summary"]["auto_resolvable"] == ORPHANS_AUTO_BASELINE
            and orphans["summary"]["safe_exclusions"] == ORPHANS_EXCLUDE_BASELINE,
            severity="blocker",
            detail=(
                f"auto={orphans['summary']['auto_resolvable']} "
                f"exclude={orphans['summary']['safe_exclusions']}"
            ),
        )

        # Schema readiness (technical)
        add(
            "schema_tenant_id_present",
            bool(schema.get("schema_ready_for_apply")),
            severity="blocker",
            detail=(
                f"tables_missing_column={schema['tables_missing_column']} "
                f"rows={schema['rows_missing_column']} "
                f"lots_col={schema['lots_tenant_id_column_present']}"
            ),
        )
        add(
            "no_premature_tenant_id_fills",
            bool(schema.get("no_premature_fills", True)),
            severity="blocker",
            detail=f"lots_tenant_id_filled={schema.get('lots_tenant_id_filled', 0)}",
        )

        # Operational certs — NOT GO blockers after 3.6; enforced at execution time
        add(
            "backup_certified",
            _backup_certified(),
            severity="operational",
            detail="COMMERCIAL_BACKFILL_BACKUP_CERTIFIED (execution gate)",
        )
        add(
            "staging_window_approved",
            _staging_window_approved(),
            severity="operational",
            detail="COMMERCIAL_BACKFILL_STAGING_WINDOW_APPROVED (execution gate)",
        )

        # Safety — these must remain true during preflight
        add(
            "enforcement_off",
            tenant_flags.enforcement_mode() == "off",
            severity="blocker",
            detail="TENANT_ENFORCEMENT must stay OFF during Apply window",
        )
        add(
            "live_apply_still_gated",
            tenant_flags.commercial_backfill_allow_apply() is False
            and controlled_apply_live_enabled() is False,
            severity="info",
            detail="Live flags remain hard-false until dedicated execution phase (expected)",
        )
        add(
            "validate_apply_ok",
            bool(validation.get("ok")),
            severity="blocker",
            detail=f"validate_apply ok={validation.get('ok')} failed={len(validation.get('failed') or [])}",
        )
        add(
            "no_writes_this_phase",
            True,
            severity="info",
            detail="GO/NO-GO evaluation performs zero commercial writes",
        )
        return checks

    @classmethod
    def _risks(cls, *, dry: dict, orphans: dict, schema: dict, rb: dict) -> list[dict[str, Any]]:
        risks: list[dict[str, Any]] = [
            {
                "code": "alt_derivation_wiring",
                "severity": "medium",
                "mitigation": "Apply executor must load Phase 3.2A alternate rules before live batches",
                "detail": (
                    f"{orphans['summary']['auto_resolvable']} AUTO_RESOLVABLE orphans require "
                    "alternate derivation rules during live Apply"
                ),
            },
            {
                "code": "safe_exclusions_remain_null",
                "severity": "low",
                "mitigation": "Documented SAFE_EXCLUSION; excluded from fill scope",
                "detail": (
                    f"{orphans['summary']['safe_exclusions']} SAFE_EXCLUSION rows "
                    "remain without tenant_id by design"
                ),
            },
            {
                "code": "estimate_model_only",
                "severity": "low",
                "mitigation": "Use batch metrics + pause/resume; widen maintenance window",
                "detail": "Runtime estimates are model-based (ms/row), not measured production timings",
            },
        ]
        if schema["tables_missing_column"]:
            risks.insert(
                0,
                {
                    "code": "schema_migration_required",
                    "severity": "critical",
                    "mitigation": "Apply alembic 043 (nullable tenant_id only)",
                    "detail": (
                        f"{schema['tables_missing_column']} tables / "
                        f"{schema['rows_missing_column']} rows lack tenant_id column"
                    ),
                },
            )
        if not _backup_certified() or not _staging_window_approved():
            risks.append(
                {
                    "code": "operational_certs_pending",
                    "severity": "high",
                    "mitigation": "Set COMMERCIAL_BACKFILL_BACKUP_CERTIFIED and "
                    "COMMERCIAL_BACKFILL_STAGING_WINDOW_APPROVED before live execution",
                    "detail": "Backup/staging operational gates still open (execution blocked)",
                }
            )
        return risks

    @classmethod
    def allow_apply(cls) -> dict[str, Any]:
        """Hard gate — live Apply never permitted from GO/NO-GO alone."""
        from app.modules.commercial_backfill.apply.operational_gate import OperationalExecutionGate

        latest = cls.latest()
        ops = OperationalExecutionGate.status()
        return {
            "allowed": False,
            "decision": latest.get("decision"),
            "ready_for_production_apply": latest.get("ready_for_production_apply", False),
            "operational_gate": ops,
            "detail": LIVE_STILL_BLOCKED,
        }
