"""Tenant members API — /tenant/members/* endpoints (Phase 2.3)."""

from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_authenticated_user, AuthenticatedUser
from app.core.database import get_db
from app.core import tenant_flags
from app.modules.identity.schemas.identity import MembershipOut, RolesUpdate
from app.modules.identity.services.membership_service import MembershipService
from app.platform.tenancy.context import get_tenant_context

router = APIRouter(prefix="/tenant/members", tags=["tenant-members"])


def _require_tenant_id() -> UUID:
    ctx = get_tenant_context()
    if ctx is None or ctx.tenant_id is None:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Tenant context required")
    return ctx.tenant_id


@router.get("", response_model=list[MembershipOut])
async def list_members(
    auth: AuthenticatedUser = Depends(get_authenticated_user),
    db: AsyncSession = Depends(get_db),
):
    tenant_id = _require_tenant_id()
    members = await MembershipService.list_tenant_members(db, tenant_id)
    return members


@router.get("/{membership_id}", response_model=MembershipOut)
async def get_member(
    membership_id: UUID,
    auth: AuthenticatedUser = Depends(get_authenticated_user),
    db: AsyncSession = Depends(get_db),
):
    membership = await MembershipService.get_by_id(db, membership_id)
    if membership is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Membership not found")
    tenant_id = _require_tenant_id()
    if membership.tenant_id != tenant_id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Membership not found")
    return membership


@router.post("/{membership_id}/activate", response_model=MembershipOut)
async def activate_member(
    membership_id: UUID,
    auth: AuthenticatedUser = Depends(get_authenticated_user),
    db: AsyncSession = Depends(get_db),
):
    membership = await MembershipService.get_by_id(db, membership_id)
    if membership is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Membership not found")
    tenant_id = _require_tenant_id()
    if membership.tenant_id != tenant_id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Cross-tenant operation denied")
    membership = await MembershipService.activate(db, membership)
    await db.commit()
    return membership


@router.post("/{membership_id}/suspend", response_model=MembershipOut)
async def suspend_member(
    membership_id: UUID,
    auth: AuthenticatedUser = Depends(get_authenticated_user),
    db: AsyncSession = Depends(get_db),
):
    membership = await MembershipService.get_by_id(db, membership_id)
    if membership is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Membership not found")
    tenant_id = _require_tenant_id()
    if membership.tenant_id != tenant_id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Cross-tenant operation denied")
    membership = await MembershipService.suspend(db, membership)
    await db.commit()
    return membership


@router.post("/{membership_id}/reactivate", response_model=MembershipOut)
async def reactivate_member(
    membership_id: UUID,
    auth: AuthenticatedUser = Depends(get_authenticated_user),
    db: AsyncSession = Depends(get_db),
):
    membership = await MembershipService.get_by_id(db, membership_id)
    if membership is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Membership not found")
    tenant_id = _require_tenant_id()
    if membership.tenant_id != tenant_id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Cross-tenant operation denied")
    membership = await MembershipService.activate(db, membership)
    await db.commit()
    return membership


@router.post("/{membership_id}/terminate", response_model=MembershipOut)
async def terminate_member(
    membership_id: UUID,
    auth: AuthenticatedUser = Depends(get_authenticated_user),
    db: AsyncSession = Depends(get_db),
):
    membership = await MembershipService.get_by_id(db, membership_id)
    if membership is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Membership not found")
    tenant_id = _require_tenant_id()
    if membership.tenant_id != tenant_id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Cross-tenant operation denied")
    membership = await MembershipService.terminate(db, membership)
    await db.commit()
    return membership


@router.put("/{membership_id}/roles")
async def update_member_roles(
    membership_id: UUID,
    body: RolesUpdate,
    auth: AuthenticatedUser = Depends(get_authenticated_user),
    db: AsyncSession = Depends(get_db),
):
    membership = await MembershipService.get_by_id(db, membership_id)
    if membership is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Membership not found")
    tenant_id = _require_tenant_id()
    if membership.tenant_id != tenant_id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Cross-tenant operation denied")

    # Remove existing, then assign new
    from app.models.tenant_rbac import MembershipRole
    from sqlalchemy import select
    import datetime

    existing = await db.execute(
        select(MembershipRole).where(
            MembershipRole.membership_id == membership_id,
            MembershipRole.deleted_at.is_(None),
        )
    )
    for mr in existing.scalars().all():
        mr.deleted_at = datetime.datetime.now(datetime.UTC)

    for role_id in body.role_ids:
        await MembershipService.assign_role(db, membership_id=membership_id, tenant_role_id=role_id)

    await db.commit()
    return {"status": "ok", "roles_assigned": len(body.role_ids)}
