"""Phase 3.1 — Controlled FGLC tenant activation (platform rows only).

Never backfills commercial tables. Never alters passwords. Default mode: dry_run.
"""

from app.modules.fglc_activation.services.activation_service import FglcActivationService

__all__ = ["FglcActivationService"]
