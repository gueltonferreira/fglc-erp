"""Phase 3.3 — Apply preparation constants (READINESS ONLY).

Controlled apply is deferred to Phase 3.4. No UPDATE/INSERT/DELETE here.
"""

from __future__ import annotations

from app.modules.commercial_backfill.constants import DEFAULT_BATCH_SIZE

PHASE_APPLY_PREP = "3.3"
APPLY_PREP_MIGRATION_NAME = "fglc_commercial_backfill_apply_prep_3_3"

READINESS_ONLY = True

APPLY_STILL_BLOCKED_DETAIL = (
    "Planning engines (apply/engine) never write tenant_id. "
    "Official production Apply is OfficialBackfillRuntime via "
    "python -m app.modules.commercial_backfill.runtime.cli"
)

# Dual confirmation tokens required in future Phase 3.4 (not accepted now).
DUAL_CONFIRM_PHRASE = "APPLY-FGLC-COMMERCIAL-BACKFILL"
DUAL_CONFIRM_PHRASE_2 = "I-UNDERSTAND-THIS-WRITES-TENANT-ID"

# Performance model for estimates (conservative join-heavy updates).
MS_PER_ROW_ESTIMATE = 5.0
MS_PER_BATCH_OVERHEAD = 50.0
ROWS_TO_FILL_BASELINE = 20263  # Phase 3.2 projection
ORPHANS_AUTO_BASELINE = 919
ORPHANS_EXCLUDE_BASELINE = 56

CHECKPOINT_SCHEMA_VERSION = 1
ROLLBACK_JOURNAL_SCHEMA_VERSION = 1
