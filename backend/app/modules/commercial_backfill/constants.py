"""Constants for FGLC commercial backfill dry-run (Phase 3.2).

Apply is permanently blocked in this phase.
"""

from __future__ import annotations

MIGRATION_NAME = "fglc_commercial_backfill_3_2"
PHASE = "3.2"
DEFAULT_BATCH_SIZE = 500

# Apply must never succeed during Phase 3.2–3.3.
APPLY_BLOCKED_DETAIL = (
    "Commercial backfill APPLY is blocked until Phase 3.4 (Controlled Apply). "
    "Phases 3.2/3.2A/3.3 allow dry-run, orphan classification, and readiness preparation only."
)

FORBIDDEN_WRITE_TABLES = (
    "lots",
    "clients",
    "contracts",
    "reservations",
    "payments",
    "receipts",
    "developments",
    "workflow_instances",
    "documents",
    "leads",
    "settlement_obligations",
    "users",
)
