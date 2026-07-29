"""Identity API — /identity/* endpoints (Phase 2.3)."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_authenticated_user, AuthenticatedUser
from app.core.database import get_db
from app.core import tenant_flags
from app.modules.identity.schemas.identity import GlobalUserOut, GlobalUserUpdate, TenantListItem
from app.modules.identity.services.global_user_service import GlobalUserService
from app.modules.identity.services.dual_identity_service import DualIdentityService
from app.modules.identity.services.tenant_selection_service import TenantSelectionService

router = APIRouter(prefix="/identity", tags=["identity"])


@router.get("/me", response_model=GlobalUserOut)
async def get_my_identity(
    auth: AuthenticatedUser = Depends(get_authenticated_user),
    db: AsyncSession = Depends(get_db),
):
    if not tenant_flags.global_identity_enabled():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Not available")

    global_user = await DualIdentityService.get_global_user_for_legacy(db, auth.user.id)
    if global_user is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Global identity not linked")
    return global_user


@router.patch("/me", response_model=GlobalUserOut)
async def update_my_identity(
    body: GlobalUserUpdate,
    auth: AuthenticatedUser = Depends(get_authenticated_user),
    db: AsyncSession = Depends(get_db),
):
    if not tenant_flags.global_identity_enabled():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Not available")

    global_user = await DualIdentityService.get_global_user_for_legacy(db, auth.user.id)
    if global_user is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Global identity not linked")

    kwargs = {}
    if body.full_name is not None:
        kwargs["full_name"] = body.full_name
    if body.phone is not None:
        kwargs["phone"] = body.phone

    if kwargs:
        global_user = await GlobalUserService.update_profile(db, global_user, **kwargs)
        await db.commit()
    return global_user


@router.get("/me/tenants", response_model=list[TenantListItem])
async def list_my_tenants(
    auth: AuthenticatedUser = Depends(get_authenticated_user),
    db: AsyncSession = Depends(get_db),
):
    if not tenant_flags.global_identity_enabled():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Not available")

    global_user = await DualIdentityService.get_global_user_for_legacy(db, auth.user.id)
    if global_user is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Global identity not linked")

    tenants = await TenantSelectionService.list_available_tenants(db, global_user.id)
    return tenants
