"""Platform domain-tenancy read APIs (Phase 2.5) — catalog only, no commercial mutation."""

from __future__ import annotations

from fastapi import APIRouter, Depends

from app.api.deps import AuthenticatedUser, get_authenticated_user
from app.modules.domain_tenancy.services.domain_services import DomainScopeCatalog

router = APIRouter(prefix="/platform/domain-tenancy", tags=["domain-tenancy"])


@router.get("/catalog")
async def domain_scope_catalog(
    _auth: AuthenticatedUser = Depends(get_authenticated_user),
):
    """List entity → tenant scope strategies (direct vs join). No data migration."""
    return {
        "backfill_executed": False,
        "commercial_tables_altered": False,
        "strategies": DomainScopeCatalog.catalog(),
    }
