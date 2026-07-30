"""Platform API for FGLC tenant activation (Phase 3.1).

Dry-run by default. Apply blocked in production. Never commercial backfill.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, Header, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import AuthenticatedUser, require_permission
from app.core import tenant_flags
from app.core.database import get_db
from app.core.permissions import PermissionCode
from app.modules.fglc_activation.branding_resolver import resolve_branding
from app.modules.fglc_activation.services.activation_service import FglcActivationService
from app.models.tenant import FGLC_TENANT_ID, FGLC_TENANT_SLUG

router = APIRouter(prefix="/platform/migrations/fglc-activation", tags=["fglc-activation"])


def _require_enabled() -> None:
    if not tenant_flags.fglc_tenant_activation_enabled():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Not available")


class ActivationRequest(BaseModel):
    idempotency_key: str | None = Field(default=None, max_length=128)
    force_identity: bool = False
    force_membership: bool = False
    force_subscription: bool = False


@router.post("/dry-run")
async def fglc_activation_dry_run(
    body: ActivationRequest | None = None,
    x_correlation_id: str | None = Header(default=None, alias="X-Correlation-Id"),
    _auth: AuthenticatedUser = Depends(require_permission(PermissionCode.PLATFORM_TENANTS_MANAGE)),
    db: AsyncSession = Depends(get_db),
):
    _require_enabled()
    body = body or ActivationRequest()
    report = await FglcActivationService.dry_run(
        db,
        correlation_id=x_correlation_id,
        idempotency_key=body.idempotency_key,
    )
    await db.rollback()  # never persist dry-run
    return report


@router.post("/apply")
async def fglc_activation_apply(
    body: ActivationRequest | None = None,
    x_correlation_id: str | None = Header(default=None, alias="X-Correlation-Id"),
    _auth: AuthenticatedUser = Depends(require_permission(PermissionCode.PLATFORM_TENANTS_MANAGE)),
    db: AsyncSession = Depends(get_db),
):
    _require_enabled()
    body = body or ActivationRequest()
    report = await FglcActivationService.apply(
        db,
        correlation_id=x_correlation_id,
        idempotency_key=body.idempotency_key,
        force_identity=body.force_identity,
        force_membership=body.force_membership,
        force_subscription=body.force_subscription,
    )
    if report.get("persisted"):
        await db.commit()
    else:
        await db.rollback()
    return report


@router.get("/report")
async def fglc_activation_report(
    _auth: AuthenticatedUser = Depends(require_permission(PermissionCode.PLATFORM_TENANTS_MANAGE)),
    db: AsyncSession = Depends(get_db),
):
    _require_enabled()
    report = await FglcActivationService.latest_report(db)
    await db.rollback()
    return report


@router.post("/validate")
async def fglc_activation_validate(
    _auth: AuthenticatedUser = Depends(require_permission(PermissionCode.PLATFORM_TENANTS_MANAGE)),
    db: AsyncSession = Depends(get_db),
):
    _require_enabled()
    result = await FglcActivationService.validate(db)
    await db.rollback()
    return result


@router.post("/rollback")
async def fglc_activation_rollback(
    _auth: AuthenticatedUser = Depends(require_permission(PermissionCode.PLATFORM_TENANTS_MANAGE)),
    db: AsyncSession = Depends(get_db),
):
    _require_enabled()
    if not tenant_flags.fglc_activation_apply_allowed():
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Rollback blocked outside apply-capable env")
    result = await FglcActivationService.rollback_bootstrap(db)
    if result.get("ok"):
        await db.commit()
    else:
        await db.rollback()
    return result


@router.get("/branding-preview")
async def fglc_branding_preview(
    scope: str = "tenant",
    _auth: AuthenticatedUser = Depends(require_permission(PermissionCode.PLATFORM_TENANTS_MANAGE)),
    db: AsyncSession = Depends(get_db),
):
    """Preview branding resolution (FGLC vs Zentra). Read-only."""
    _require_enabled()
    if scope == "platform":
        data = await resolve_branding(db, scope="platform")
    else:
        data = await resolve_branding(db, tenant_id=FGLC_TENANT_ID, slug=FGLC_TENANT_SLUG)
    await db.rollback()
    return data
