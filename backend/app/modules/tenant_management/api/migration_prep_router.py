"""Platform API for migration preparation dry-run (Phase 2.4).

Read-only inventory + association planning. Never migrates commercial data.
"""

from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import AuthenticatedUser, get_authenticated_user, require_permission
from app.core import tenant_flags
from app.core.database import get_db
from app.core.permissions import PermissionCode
from app.models.tenant import FGLC_TENANT_ID
from app.modules.tenant_management.migration_prep import (
    AssociationPrepService,
    MigrationChecksumService,
    inventory_summary,
)

router = APIRouter(prefix="/platform/migration-prep", tags=["migration-prep"])


def _require_prep_enabled() -> None:
    if not tenant_flags.migration_prep_enabled():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Not available")


class PlanAssociationRequest(BaseModel):
    entity_type: str = Field(min_length=1, max_length=64)
    entity_id: UUID
    tenant_id: UUID | None = None
    association_method: str = "manual_plan"
    metadata: dict | None = None


@router.get("/inventory")
async def get_inventory(
    _auth: AuthenticatedUser = Depends(require_permission(PermissionCode.PLATFORM_TENANTS_MANAGE)),
):
    _require_prep_enabled()
    return inventory_summary()


@router.get("/dry-run")
async def dry_run_checksum(
    tenant_id: UUID | None = None,
    persist: bool = False,
    auth: AuthenticatedUser = Depends(require_permission(PermissionCode.PLATFORM_TENANTS_MANAGE)),
    db: AsyncSession = Depends(get_db),
):
    _require_prep_enabled()
    tid = tenant_id or FGLC_TENANT_ID
    report = await MigrationChecksumService.dry_run_report(
        db, tenant_id=tid, persist_status=persist
    )
    if persist:
        await db.commit()
    return report


@router.get("/enforcement-status")
async def enforcement_status(
    _auth: AuthenticatedUser = Depends(get_authenticated_user),
):
    """Public-to-auth status of enforcement flags (no secrets)."""
    return {
        "foundations_enabled": tenant_flags.foundations_enabled(),
        "enforcement_mode": tenant_flags.enforcement_mode(),
        "enforcement_soft": tenant_flags.enforcement_soft(),
        "enforcement_hard": tenant_flags.enforcement_hard(),
        "should_block_on_conflict": tenant_flags.should_block_on_conflict(),
        "migration_prep_enabled": tenant_flags.migration_prep_enabled(),
        "allow_default_tenant": tenant_flags.allow_default_tenant(),
    }


@router.post("/associations", status_code=status.HTTP_201_CREATED)
async def plan_association(
    body: PlanAssociationRequest,
    auth: AuthenticatedUser = Depends(require_permission(PermissionCode.PLATFORM_TENANTS_MANAGE)),
    db: AsyncSession = Depends(get_db),
):
    _require_prep_enabled()
    tid = body.tenant_id or FGLC_TENANT_ID
    row = await AssociationPrepService.plan_association(
        db,
        entity_type=body.entity_type,
        entity_id=body.entity_id,
        tenant_id=tid,
        association_method=body.association_method,
        planned_by=auth.user.id,
        metadata=body.metadata,
    )
    await db.commit()
    return {
        "id": str(row.id),
        "entity_type": row.entity_type,
        "entity_id": str(row.entity_id),
        "tenant_id": str(row.tenant_id),
        "status": row.status,
    }


@router.get("/associations")
async def list_associations(
    tenant_id: UUID | None = None,
    entity_type: str | None = None,
    _auth: AuthenticatedUser = Depends(require_permission(PermissionCode.PLATFORM_TENANTS_MANAGE)),
    db: AsyncSession = Depends(get_db),
):
    _require_prep_enabled()
    tid = tenant_id or FGLC_TENANT_ID
    rows = await AssociationPrepService.list_for_tenant(db, tid, entity_type=entity_type)
    return [
        {
            "id": str(r.id),
            "entity_type": r.entity_type,
            "entity_id": str(r.entity_id),
            "tenant_id": str(r.tenant_id),
            "status": r.status,
            "association_method": r.association_method,
        }
        for r in rows
    ]
