"""Phase 3.4 — Controlled Apply constants.

Execution flow is fully implemented. Live DB writes remain gated until Phase 3.5.
"""

from __future__ import annotations

PHASE_CONTROLLED = "3.4"
CONTROLLED_APPLY_MIGRATION = "fglc_commercial_backfill_controlled_apply_3_4"

# Dual confirmation (unchanged phrases from 3.3 prep).
DUAL_CONFIRM_PHRASE = "APPLY-FGLC-COMMERCIAL-BACKFILL"
DUAL_CONFIRM_PHRASE_2 = "I-UNDERSTAND-THIS-WRITES-TENANT-ID"

LIVE_BLOCKED_DETAIL = (
    "Controlled Apply does not write tenant_id. "
    "Official production Apply / Rollback / Resume / Checkpoints: "
    "python -m app.modules.commercial_backfill.runtime.cli "
    "(OfficialBackfillRuntime)."
)

SESSION_STATES = (
    "idle",
    "prepared",
    "confirmed",
    "running",
    "paused",
    "completed",
    "failed",
    "rolled_back",
    "aborted",
)
