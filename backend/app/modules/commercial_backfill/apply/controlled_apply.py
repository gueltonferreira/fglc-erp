"""Controlled Apply session state machine (Phase 3.4) — planning/rehearsal only.

Live tenant_id writes are NOT performed here. Official Apply / Rollback /
Resume / Checkpoints live in OfficialBackfillRuntime:
  python -m app.modules.commercial_backfill.runtime.cli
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

from sqlalchemy.ext.asyncio import AsyncSession

from app.core import tenant_flags
from app.models.tenant import FGLC_TENANT_ID
from app.modules.commercial_backfill.apply.audit_logger import AuditLogger
from app.modules.commercial_backfill.apply.batch_executor import BatchExecutor
from app.modules.commercial_backfill.apply.checkpoint_manager import CheckpointManager
from app.modules.commercial_backfill.apply.constants import (
    MS_PER_BATCH_OVERHEAD,
    MS_PER_ROW_ESTIMATE,
    ROWS_TO_FILL_BASELINE,
)
from app.modules.commercial_backfill.apply.controlled_constants import (
    CONTROLLED_APPLY_MIGRATION,
    DUAL_CONFIRM_PHRASE,
    DUAL_CONFIRM_PHRASE_2,
    LIVE_BLOCKED_DETAIL,
    PHASE_CONTROLLED,
)
from app.modules.commercial_backfill.apply.engine import BackfillApplyEngine
from app.modules.commercial_backfill.apply.progress_tracker import ProgressTracker
from app.modules.commercial_backfill.apply.readiness import (
    ApplyNotAllowedError,
    assert_planning_allowed,
)
from app.modules.commercial_backfill.apply.resume_engine import ResumeEngine
from app.modules.commercial_backfill.apply.rollback_manager import RollbackManager
from app.modules.commercial_backfill.apply.transaction_manager import TransactionManager
from app.modules.commercial_backfill.checksums import integrity_report

_lock = Lock()
_session: dict[str, Any] | None = None


from app.core import tenant_flags


def controlled_apply_live_enabled() -> bool:
    """Delegates to the single official unlock flag (no alternate live path)."""
    return tenant_flags.controlled_apply_live_enabled()


class ControlledApplyController:
    """Full controlled-apply execution flow. Live writes blocked until 3.5."""

    # ── Session helpers ──────────────────────────────────────────────────────

    @classmethod
    def _get(cls) -> dict[str, Any] | None:
        with _lock:
            return deepcopy(_session) if _session else None

    @classmethod
    def _set(cls, session: dict[str, Any] | None) -> None:
        with _lock:
            global _session
            _session = deepcopy(session) if session else None

    @classmethod
    def _update(cls, **fields: Any) -> dict[str, Any]:
        with _lock:
            global _session
            if _session is None:
                raise ApplyNotAllowedError("No controlled-apply session; call prepare first")
            _session.update(fields)
            _session["updated_at"] = datetime.datetime.now(datetime.UTC).isoformat()
            return deepcopy(_session)

    @classmethod
    def clear(cls) -> None:
        cls._set(None)

    # ── prepare ──────────────────────────────────────────────────────────────

    @classmethod
    async def prepare(
        cls,
        db: AsyncSession,
        *,
        correlation_id: str | None = None,
        batch_size: int | None = None,
    ) -> dict[str, Any]:
        assert_planning_allowed(operation="controlled.prepare")
        corr = correlation_id or str(uuid.uuid4())
        prep = await BackfillApplyEngine.prepare_apply(
            db, correlation_id=corr, batch_size=batch_size
        )
        integrity = await integrity_report(db)
        session = {
            "session_id": str(uuid.uuid4()),
            "phase": PHASE_CONTROLLED,
            "migration_name": CONTROLLED_APPLY_MIGRATION,
            "state": "prepared",
            "correlation_id": corr,
            "confirmed": False,
            "confirm_phrases_accepted": False,
            "live_execution": False,
            "live_enabled": controlled_apply_live_enabled(),
            "apply_executed": False,
            "tenant_id_written": False,
            "rows_updated": 0,
            "batches_completed": 0,
            "batches_failed": 0,
            "paused": False,
            "prepare_report": {
                "checkpoints_total": prep["checkpoints"]["total"],
                "plan_id": prep["checkpoints"]["plan_id"],
                "batch_size": prep["batch_size"],
                "estimates": prep["estimates"],
                "integrity_checksum": prep["integrity"]["checksum_before"],
                "components": prep["components"],
            },
            "pre_apply_integrity": integrity.get("checksum_before"),
            "metrics": {
                "started_at": None,
                "finished_at": None,
                "elapsed_ms": 0,
                "batches_rehearsed": 0,
                "checkpoints_rehearsed": 0,
                "validations_run": 0,
                "rollbacks_invoked": 0,
            },
            "audit_trail": [],
            "error": None,
            "created_at": datetime.datetime.now(datetime.UTC).isoformat(),
            "updated_at": datetime.datetime.now(datetime.UTC).isoformat(),
        }
        cls._set(session)
        cls._audit("prepare", {"session_id": session["session_id"]})
        AuditLogger.log(action="controlled.prepare", detail={"state": "prepared"}, correlation_id=corr)
        return cls.status()

    # ── confirm ──────────────────────────────────────────────────────────────

    @classmethod
    def confirm(
        cls,
        *,
        phrase: str,
        phrase_2: str,
        operator: str | None = None,
    ) -> dict[str, Any]:
        assert_planning_allowed(operation="controlled.confirm")
        session = cls._get()
        if session is None:
            raise ApplyNotAllowedError("No session; prepare first")
        if session["state"] not in {"prepared", "confirmed", "paused"}:
            raise ApplyNotAllowedError(f"Cannot confirm from state={session['state']}")
        ok = phrase == DUAL_CONFIRM_PHRASE and phrase_2 == DUAL_CONFIRM_PHRASE_2
        if not ok:
            cls._audit("confirm_rejected", {"operator": operator})
            raise ApplyNotAllowedError(
                "Dual confirmation failed. Required phrases do not match."
            )
        cls._update(
            state="confirmed",
            confirmed=True,
            confirm_phrases_accepted=True,
            confirmed_by=operator or "unknown",
            confirmed_at=datetime.datetime.now(datetime.UTC).isoformat(),
            live_execution=False,
            note=(
                "Confirmed for controlled flow. LIVE writes remain blocked until Phase 3.5."
            ),
        )
        cls._audit("confirm", {"operator": operator or "unknown"})
        AuditLogger.log(action="controlled.confirm", detail={"ok": True})
        return cls.status()

    # ── start ────────────────────────────────────────────────────────────────

    @classmethod
    async def start(
        cls,
        db: AsyncSession,
        *,
        max_batches: int | None = None,
        force_live: bool = False,
    ) -> dict[str, Any]:
        """Start controlled apply.

        Phase 3.4: rehearses the execution flow (validate → batch plan → checkpoint →
        pre/post compare) without UPDATE. Live mode is hard-blocked.
        """
        assert_planning_allowed(operation="controlled.start")
        session = cls._get()
        if session is None:
            raise ApplyNotAllowedError("No session; prepare first")
        if not session.get("confirmed"):
            raise ApplyNotAllowedError("Confirmation required before start")
        if session["state"] not in {"confirmed", "paused"}:
            raise ApplyNotAllowedError(f"Cannot start from state={session['state']}")

        if force_live or controlled_apply_live_enabled():
            from app.modules.commercial_backfill.apply.operational_gate import OperationalExecutionGate

            OperationalExecutionGate.assert_execution_allowed(operation="controlled.start_live")
            # Even if requested, live writes remain blocked until execution phase unlock.
            raise ApplyNotAllowedError(LIVE_BLOCKED_DETAIL)

        # Rehearsal path — no writes
        started = datetime.datetime.now(datetime.UTC)
        cls._update(
            state="running",
            paused=False,
            metrics={
                **session["metrics"],
                "started_at": started.isoformat(),
            },
        )
        cls._audit("start_rehearsal", {"live": False})

        cp = CheckpointManager.show()
        if not cp.get("ready"):
            await BackfillApplyEngine.prepare_apply(db, correlation_id=session["correlation_id"])
            cp = CheckpointManager.show()

        slots = cp["plan"]["slots"]
        limit = max_batches if max_batches is not None else len(slots)
        rehearsed = 0
        integrity_before = await integrity_report(db)
        pre_cs = integrity_before.get("checksum_before")

        nested = await db.begin_nested()
        try:
            for slot in slots[:limit]:
                # Per-batch validation
                session = cls._get()
                if session and session.get("paused"):
                    break
                cls._validate_batch_preflight(slot)
                # Transaction plan (no begin)
                TransactionManager.plan_transaction(
                    checkpoint_id=slot["checkpoint_id"],
                    table_name=slot["table_name"],
                    row_limit=slot["limit"],
                    correlation_id=session["correlation_id"] if session else None,
                )
                # Batch plan only
                BatchExecutor.plan_batches(
                    table_name=slot["table_name"],
                    row_count=slot["limit"],
                    batch_size=slot["limit"] or 1,
                )
                # Checkpoint rehearsal
                CheckpointManager.mark_simulated(slot["checkpoint_id"], checksum=pre_cs or "n/a")
                ProgressTracker.record_simulation(rows=slot["limit"], batches=1)
                # Post-batch compare (must be unchanged)
                integrity_after = await integrity_report(db)
                post_cs = integrity_after.get("checksum_before")
                if post_cs != pre_cs:
                    # Should never happen in rehearsal — treat as failure
                    cls._update(state="failed", error="integrity drift during rehearsal")
                    raise ApplyNotAllowedError("Integrity checksum changed during rehearsal")
                rehearsed += 1
                cls._bump_metrics(batches_rehearsed=1, checkpoints_rehearsed=1, validations_run=1)
            finished = datetime.datetime.now(datetime.UTC)
            elapsed = int((finished - started).total_seconds() * 1000)
            final_state = "paused" if (cls._get() or {}).get("paused") else "completed"
            # completed here means rehearsal completed — NOT live apply
            cls._update(
                state=final_state,
                apply_executed=False,
                tenant_id_written=False,
                rows_updated=0,
                batches_completed=0,
                metrics={
                    **(cls._get() or {}).get("metrics", {}),
                    "finished_at": finished.isoformat(),
                    "elapsed_ms": elapsed,
                    "batches_rehearsed": rehearsed,
                },
                rehearsal={
                    "checkpoints_rehearsed": rehearsed,
                    "live_writes": False,
                    "integrity_before": pre_cs,
                    "integrity_after": pre_cs,
                    "integrity_unchanged": True,
                },
            )
            cls._audit("start_rehearsal_complete", {"rehearsed": rehearsed})
            AuditLogger.log(
                action="controlled.start_rehearsal",
                detail={"rehearsed": rehearsed, "live": False},
            )
            return cls.status()
        finally:
            await nested.rollback()

    # ── pause / resume ───────────────────────────────────────────────────────

    @classmethod
    def pause(cls) -> dict[str, Any]:
        assert_planning_allowed(operation="controlled.pause")
        session = cls._get()
        if session is None:
            raise ApplyNotAllowedError("No session")
        if session["state"] != "running":
            # Allow pause signal even if between batches in rehearsal
            if session["state"] not in {"running", "confirmed"}:
                raise ApplyNotAllowedError(f"Cannot pause from state={session['state']}")
        cls._update(state="paused", paused=True)
        cls._audit("pause", {})
        ResumeEngine.prepare(plan_id=session.get("prepare_report", {}).get("plan_id"))
        return cls.status()

    @classmethod
    async def resume(cls, db: AsyncSession, *, max_batches: int | None = None) -> dict[str, Any]:
        assert_planning_allowed(operation="controlled.resume")
        session = cls._get()
        if session is None:
            raise ApplyNotAllowedError("No session")
        if session["state"] != "paused":
            raise ApplyNotAllowedError(f"Cannot resume from state={session['state']}")
        if not session.get("confirmed"):
            raise ApplyNotAllowedError("Session must remain confirmed to resume")
        cls._update(state="confirmed", paused=False)
        cls._audit("resume", {})
        # Continue rehearsal from remaining planned checkpoints
        return await cls.start(db, max_batches=max_batches, force_live=False)

    # ── rollback ─────────────────────────────────────────────────────────────

    @classmethod
    async def rollback(cls, db: AsyncSession, *, reason: str | None = None) -> dict[str, Any]:
        """Validate rollback path. No commercial rows to reverse in Phase 3.4."""
        assert_planning_allowed(operation="controlled.rollback")
        session = cls._get()
        if session is None:
            raise ApplyNotAllowedError("No session")
        # Cannot call live rollback executor
        try:
            RollbackManager.execute_rollback()
        except ApplyNotAllowedError:
            pass
        rb = RollbackManager.status()
        integrity = await integrity_report(db)
        cls._bump_metrics(rollbacks_invoked=1)
        cls._update(
            state="rolled_back",
            apply_executed=False,
            tenant_id_written=False,
            rows_updated=0,
            rollback={
                "invoked": True,
                "executed_against_db": False,
                "reason": reason or "operator_requested",
                "journal_ready": rb.get("ready", False),
                "integrity_checksum": integrity.get("checksum_before"),
                "note": "No tenant_id rows were written; rollback is a no-op against data",
            },
        )
        cls._audit("rollback_rehearsal", {"reason": reason})
        AuditLogger.log(action="controlled.rollback_rehearsal", detail={"reason": reason})
        return cls.status()

    # ── status / verify ──────────────────────────────────────────────────────

    @classmethod
    def status(cls) -> dict[str, Any]:
        session = cls._get()
        if session is None:
            return {
                "ok": True,
                "phase": PHASE_CONTROLLED,
                "state": "idle",
                "apply_executed": False,
                "tenant_id_written": False,
                "live_enabled": controlled_apply_live_enabled(),
                "execution_flow": "READY",
                "components": {
                    "ControlledApplyController": "READY",
                    "BatchProcessing": "READY",
                    "Rollback": "READY",
                    "Resume": "READY",
                    "Checkpoints": "READY",
                },
            }
        return {
            "ok": True,
            "phase": PHASE_CONTROLLED,
            "session_id": session["session_id"],
            "state": session["state"],
            "confirmed": session.get("confirmed", False),
            "apply_executed": session.get("apply_executed", False),
            "tenant_id_written": session.get("tenant_id_written", False),
            "rows_updated": session.get("rows_updated", 0),
            "live_execution": False,
            "live_enabled": False,
            "live_blocked_detail": LIVE_BLOCKED_DETAIL,
            "paused": session.get("paused", False),
            "metrics": session.get("metrics"),
            "rehearsal": session.get("rehearsal"),
            "rollback": session.get("rollback"),
            "prepare_report": session.get("prepare_report"),
            "audit_trail": session.get("audit_trail", [])[-20:],
            "tenant_enforcement": tenant_flags.enforcement_mode(),
            "execution_flow": "READY",
            "components": {
                "ControlledApplyController": "READY",
                "BatchProcessing": "READY",
                "Rollback": "READY",
                "Resume": "READY",
                "Checkpoints": "READY",
            },
        }

    @classmethod
    async def verify(cls, db: AsyncSession) -> dict[str, Any]:
        assert_planning_allowed(operation="controlled.verify")
        session = cls._get()
        integrity = await integrity_report(db)
        validation = await BackfillApplyEngine.validate_apply(db)
        checks = [
            {
                "check": "apply_not_executed",
                "ok": not (session or {}).get("apply_executed", False),
            },
            {
                "check": "tenant_id_not_written",
                "ok": not (session or {}).get("tenant_id_written", False),
            },
            {
                "check": "live_disabled",
                "ok": controlled_apply_live_enabled() is False,
            },
            {
                "check": "enforcement_off",
                "ok": tenant_flags.enforcement_mode() == "off",
            },
            {
                "check": "integrity_preserved",
                "ok": integrity.get("checksums_match") is True,
            },
            {
                "check": "allow_apply_flag_false",
                "ok": tenant_flags.commercial_backfill_allow_apply() is False,
            },
            {
                "check": "validator_ok",
                "ok": validation.get("ok") is True,
            },
        ]
        if session and session.get("pre_apply_integrity"):
            checks.append(
                {
                    "check": "integrity_unchanged_vs_prepare",
                    "ok": integrity.get("checksum_before") == session["pre_apply_integrity"],
                }
            )
        ok = all(c["ok"] for c in checks)
        result = {
            "ok": ok,
            "phase": PHASE_CONTROLLED,
            "checks": checks,
            "apply_executed": (session or {}).get("apply_executed", False),
            "tenant_id_written": False,
            "integrity_checksum": integrity.get("checksum_before"),
            "session_state": (session or {}).get("state", "idle"),
        }
        cls._audit("verify", {"ok": ok})
        return result

    # ── internals ────────────────────────────────────────────────────────────

    @classmethod
    def _validate_batch_preflight(cls, slot: dict[str, Any]) -> None:
        if not slot.get("checkpoint_id"):
            raise ApplyNotAllowedError("Batch missing checkpoint_id")
        if slot.get("limit", 0) < 0:
            raise ApplyNotAllowedError("Invalid batch limit")

    @classmethod
    def _audit(cls, action: str, detail: dict[str, Any]) -> None:
        session = cls._get()
        if session is None:
            return
        trail = list(session.get("audit_trail") or [])
        trail.append(
            {
                "action": action,
                "detail": detail,
                "at": datetime.datetime.now(datetime.UTC).isoformat(),
            }
        )
        cls._update(audit_trail=trail[-200:])

    @classmethod
    def _bump_metrics(cls, **deltas: int) -> None:
        session = cls._get()
        if not session:
            return
        metrics = dict(session.get("metrics") or {})
        for k, v in deltas.items():
            metrics[k] = int(metrics.get(k) or 0) + int(v)
        cls._update(metrics=metrics)

    @classmethod
    def execute_live(cls, *_args: Any, **_kwargs: Any) -> dict[str, Any]:
        from app.modules.commercial_backfill.apply.operational_gate import OperationalExecutionGate

        OperationalExecutionGate.assert_execution_allowed(operation="controlled.execute_live")
        raise ApplyNotAllowedError(LIVE_BLOCKED_DETAIL)
