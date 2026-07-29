"""Invitations API — /tenant/invitations/* and /auth/invitations/accept (Phase 2.3)."""

from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_authenticated_user, AuthenticatedUser
from app.core.database import get_db
from app.modules.identity.schemas.identity import InvitationCreate, InvitationOut, InvitationAccept, MembershipOut
from app.modules.identity.services.invitation_service import InvitationService
from app.platform.tenancy.context import get_tenant_context

router = APIRouter(tags=["invitations"])


def _require_tenant_id() -> UUID:
    ctx = get_tenant_context()
    if ctx is None or ctx.tenant_id is None:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Tenant context required")
    return ctx.tenant_id


@router.get("/tenant/invitations", response_model=list[InvitationOut])
async def list_invitations(
    auth: AuthenticatedUser = Depends(get_authenticated_user),
    db: AsyncSession = Depends(get_db),
):
    tenant_id = _require_tenant_id()
    return await InvitationService.list_for_tenant(db, tenant_id)


@router.post("/tenant/invitations", response_model=InvitationOut, status_code=status.HTTP_201_CREATED)
async def create_invitation(
    body: InvitationCreate,
    auth: AuthenticatedUser = Depends(get_authenticated_user),
    db: AsyncSession = Depends(get_db),
):
    tenant_id = _require_tenant_id()
    invitation, _raw_token = await InvitationService.create_invitation(
        db,
        tenant_id=tenant_id,
        email=body.email,
        role_codes=body.role_codes,
        invited_by=auth.user.id,
    )
    await db.commit()
    return invitation


@router.post("/tenant/invitations/{invitation_id}/resend", response_model=InvitationOut)
async def resend_invitation(
    invitation_id: UUID,
    auth: AuthenticatedUser = Depends(get_authenticated_user),
    db: AsyncSession = Depends(get_db),
):
    try:
        invitation, _raw_token = await InvitationService.resend(db, invitation_id)
        await db.commit()
        return invitation
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))


@router.post("/tenant/invitations/{invitation_id}/revoke", response_model=InvitationOut)
async def revoke_invitation(
    invitation_id: UUID,
    auth: AuthenticatedUser = Depends(get_authenticated_user),
    db: AsyncSession = Depends(get_db),
):
    try:
        invitation = await InvitationService.revoke(db, invitation_id)
        await db.commit()
        return invitation
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))


@router.post("/auth/invitations/accept", response_model=MembershipOut, status_code=status.HTTP_201_CREATED)
async def accept_invitation(
    body: InvitationAccept,
    db: AsyncSession = Depends(get_db),
):
    try:
        membership = await InvitationService.accept_invitation(
            db,
            raw_token=body.token,
            password=body.password,
            full_name=body.full_name,
        )
        await db.commit()
        return membership
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))
