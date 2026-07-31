"""Phase 3.7 — Dress rehearsal constants (clone-only simulation)."""

from __future__ import annotations

PHASE_DRESS = "3.7"
DRESS_MIGRATION = "fglc_commercial_backfill_dress_rehearsal_3_7"
DRESS_DB_SUFFIX = "_dress_rehearsal"
DRESS_DB_NAME = "fglc_erp_dress_rehearsal"
PROTECTED_SOURCE_NAMES = frozenset({"fglc_erp", "fglc", "postgres"})
