"""CLI for commercial backfill (dry-run / orphans / apply prep / controlled apply).

Phase 3.4 controlled commands:
  prepare | confirm | start | pause | resume | rollback | status | verify
"""

from __future__ import annotations

import asyncio
import json
import sys

from app.core.database import AsyncSessionLocal
from app.modules.commercial_backfill.apply.controlled_apply import ControlledApplyController
from app.modules.commercial_backfill.apply.controlled_constants import (
    DUAL_CONFIRM_PHRASE,
    DUAL_CONFIRM_PHRASE_2,
)
from app.modules.commercial_backfill.apply.engine import BackfillApplyEngine
from app.modules.commercial_backfill.apply.go_nogo_gate import GoNoGoGate
from app.modules.commercial_backfill.apply.readiness import ApplyNotAllowedError
from app.modules.commercial_backfill.services.backfill_service import CommercialBackfillService
from app.modules.commercial_backfill.services.orphan_service import OrphanResolutionService


def _print(obj: object) -> None:
    print(json.dumps(obj, indent=2, default=str))


def _arg(i: int, default: str | None = None) -> str | None:
    return sys.argv[i] if len(sys.argv) > i else default


async def _run(cmd: str) -> int:
    if cmd == "report":
        _print(CommercialBackfillService.latest_report())
        return 0
    if cmd == "diff":
        _print(CommercialBackfillService.diff())
        return 0
    if cmd == "apply":
        _print(CommercialBackfillService.apply_blocked_response())
        return 1
    if cmd == "orphans-diff":
        _print(OrphanResolutionService.diff())
        return 0
    if cmd == "orphans-export":
        print(OrphanResolutionService.export_manual_mapping_csv())
        return 0
    if cmd == "estimate-runtime":
        _print(BackfillApplyEngine.estimate_runtime())
        return 0
    if cmd == "estimate-batches":
        _print(BackfillApplyEngine.estimate_batches())
        return 0
    if cmd == "show-checkpoints":
        _print(BackfillApplyEngine.show_checkpoints())
        return 0
    if cmd == "resume-status":
        _print(BackfillApplyEngine.resume_status())
        return 0
    if cmd == "rollback-status":
        _print(BackfillApplyEngine.rollback_status())
        return 0
    if cmd == "component-status":
        _print(BackfillApplyEngine.component_status())
        return 0
    if cmd == "status":
        _print(ControlledApplyController.status())
        return 0
    if cmd in {"go-nogo-report", "preflight-report"}:
        _print(GoNoGoGate.latest())
        return 0
    if cmd == "confirm":
        phrase = _arg(2) or DUAL_CONFIRM_PHRASE
        phrase2 = _arg(3) or DUAL_CONFIRM_PHRASE_2
        operator = _arg(4) or "cli"
        try:
            _print(ControlledApplyController.confirm(phrase=phrase, phrase_2=phrase2, operator=operator))
            return 0
        except ApplyNotAllowedError as exc:
            _print({"ok": False, "error": str(exc)})
            return 1
    if cmd == "pause":
        try:
            _print(ControlledApplyController.pause())
            return 0
        except ApplyNotAllowedError as exc:
            _print({"ok": False, "error": str(exc)})
            return 1

    async with AsyncSessionLocal() as db:
        try:
            if cmd == "dry-run":
                report = await CommercialBackfillService.dry_run(db)
                await db.rollback()
            elif cmd == "validate":
                report = await CommercialBackfillService.validate(db)
                await db.rollback()
            elif cmd == "orphans":
                report = await OrphanResolutionService.classify_and_cache(db)
                await db.rollback()
                _print(
                    {
                        "decision": report.get("decision"),
                        "summary": report.get("summary"),
                        "persisted": report.get("persisted"),
                    }
                )
                return 0 if report.get("decision") in {"GO", "GO_WITH_REVIEW"} else 1
            elif cmd == "orphans-validate":
                report = await OrphanResolutionService.validate(db)
                await db.rollback()
            elif cmd == "prepare-apply":
                report = await BackfillApplyEngine.prepare_apply(db)
                await db.rollback()
            elif cmd == "validate-apply":
                report = await BackfillApplyEngine.validate_apply(db)
                await db.rollback()
            elif cmd == "simulate-apply":
                report = await BackfillApplyEngine.simulate_apply(db)
                await db.rollback()
            elif cmd == "compare-dry-runs":
                report = await BackfillApplyEngine.compare_dry_runs(db)
                await db.rollback()
            elif cmd in {"prepare", "controlled-prepare"}:
                report = await ControlledApplyController.prepare(db)
                await db.rollback()
            elif cmd == "start":
                max_batches = int(_arg(2) or "5")
                report = await ControlledApplyController.start(db, max_batches=max_batches)
                await db.rollback()
            elif cmd == "resume":
                max_batches = int(_arg(2) or "5")
                report = await ControlledApplyController.resume(db, max_batches=max_batches)
                await db.rollback()
            elif cmd == "rollback":
                reason = _arg(2) or "cli_rollback"
                report = await ControlledApplyController.rollback(db, reason=reason)
                await db.rollback()
            elif cmd == "verify":
                report = await ControlledApplyController.verify(db)
                await db.rollback()
            elif cmd in {"go-nogo", "preflight"}:
                report = await GoNoGoGate.evaluate(db)
                await db.rollback()
                _print(
                    {
                        "decision": report.get("decision"),
                        "blocker_count": report.get("blocker_count"),
                        "risk_count": report.get("risk_count"),
                        "ready_for_production_apply": report.get("ready_for_production_apply"),
                        "apply_permitted": report.get("apply_permitted"),
                        "metrics": report.get("metrics"),
                        "blockers": [
                            {"code": b["code"], "detail": b["detail"]}
                            for b in report.get("blockers", [])
                        ],
                        "risks": report.get("risks"),
                        "rollback_strategy": report.get("rollback_strategy"),
                        "recovery_strategy": report.get("recovery_strategy"),
                        "monitoring_strategy": report.get("monitoring_strategy"),
                        "tenant_id_written": report.get("tenant_id_written"),
                        "apply_executed": report.get("apply_executed"),
                        "tenant_enforcement": report.get("tenant_enforcement"),
                    }
                )
                return 0 if report.get("decision") == "GO" else 1
            else:
                print(
                    "Usage: python -m app.modules.commercial_backfill.cli "
                    "[dry-run|…|prepare|confirm|start|…|go-nogo|go-nogo-report|verify]",
                    file=sys.stderr,
                )
                return 2
        except ApplyNotAllowedError as exc:
            _print({"ok": False, "error": str(exc), "apply_blocked": True})
            await db.rollback()
            return 1
        _print(report)
        return 0 if report.get("ok", True) else 1


def main() -> None:
    cmd = sys.argv[1] if len(sys.argv) > 1 else "dry-run"
    raise SystemExit(asyncio.run(_run(cmd)))


if __name__ == "__main__":
    main()
