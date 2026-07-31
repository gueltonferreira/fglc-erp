"""FGLC commercial backfill dry-run (Phase 3.2).

Never persists. Apply permanently blocked until Phase 3.3+.
"""

from app.modules.commercial_backfill.services.backfill_service import CommercialBackfillService

__all__ = ["CommercialBackfillService"]
