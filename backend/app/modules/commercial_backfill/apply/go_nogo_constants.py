"""Phase 3.5 — GO/NO-GO gate constants (read-only preflight)."""

from __future__ import annotations

PHASE_GO_NOGO = "3.5"
GO_NOGO_MIGRATION = "fglc_commercial_backfill_go_nogo_3_5"

DECISION_GO = "GO"
DECISION_NO_GO = "NO-GO"

READY_FOR_PRODUCTION_APPLY = "READY FOR PRODUCTION APPLY"
NOT_READY = "NOT READY — blockers present; Apply forbidden"

LIVE_STILL_BLOCKED = (
    "Phase 3.5 is a GO/NO-GO preflight only. "
    "No commercial writes are performed. "
    "Live Apply remains gated until an explicit production execution phase after GO."
)
