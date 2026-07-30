"""Phase 2.6 — Commercial integration readiness (adapters only; OFF by default).

Does not wire commercial routers. Does not backfill or mutate commercial data.
"""

from app.modules.commercial_tenancy.services.readiness_service import CommercialReadinessService

__all__ = ["CommercialReadinessService"]
