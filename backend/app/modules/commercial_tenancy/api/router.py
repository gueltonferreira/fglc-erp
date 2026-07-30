"""Platform API for commercial tenancy readiness (Phase 2.6).

Status/catalog only. Gated by COMMERCIAL_TENANCY_READINESS_ENABLED (default off).
Never migrates commercial data. Never wires production routers.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status

from app.api.deps import AuthenticatedUser, get_authenticated_user
from app.core import tenant_flags
from app.modules.commercial_tenancy.services.readiness_service import CommercialReadinessService

router = APIRouter(prefix="/platform/commercial-tenancy", tags=["commercial-tenancy"])


def _require_readiness_enabled() -> None:
    if not tenant_flags.commercial_tenancy_readiness_enabled():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Not available")


@router.get("/status")
async def commercial_tenancy_status(
    _auth: AuthenticatedUser = Depends(get_authenticated_user),
):
    """Adapter readiness catalog. 404 when flag off (default)."""
    _require_readiness_enabled()
    return CommercialReadinessService.status()


@router.get("/modules")
async def commercial_tenancy_modules(
    _auth: AuthenticatedUser = Depends(get_authenticated_user),
):
    _require_readiness_enabled()
    return {
        "modules": CommercialReadinessService.covered_modules(),
        "wiring_enabled": tenant_flags.commercial_tenancy_wiring_enabled(),
        "backfill_executed": False,
    }
