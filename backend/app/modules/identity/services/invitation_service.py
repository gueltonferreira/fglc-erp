"""Invitation service — create, accept, resend, revoke (Phase 2.3)."""

from __future__ import annotations

import datetime
import hashlib
import secrets
from uuid import UUID

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.tenant_invitation import TenantInvitation
from app.models.tenant_membership import TenantMembership
from app.models.global_user import GlobalUser
from app.models.tenant_management_enums import MembershipStatus
from app.modules.identity.services.global_user_service import GlobalUserService
from app.modules.identity.services.membership_service import MembershipService

INVITATION_EXPIRY_HOURS = 72
TOKEN_BYTES = 32


def _hash_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


class InvitationService:

    @classmethod
    async def create_invitation(
        cls,
        db: AsyncSession,
        *,
        tenant_id: UUID,
        email: str,
        role_codes: list[str] | None = None,
        invited_by: UUID | None = None,
    ) -> tuple[TenantInvitation, str]:
        """Create invitation. Returns (invitation, raw_token)."""
        normalized_email = email.strip().lower()

        # Invalidate any existing pending invitation for same email+tenant
        await db.execute(
            update(TenantInvitation)
            .where(
                TenantInvitation.tenant_id == tenant_id,
                TenantInvitation.email == normalized_email,
                TenantInvitation.status == "pending",
            )
            .values(status="revoked")
        )

        raw_token = secrets.token_urlsafe(TOKEN_BYTES)
        token_hash = _hash_token(raw_token)

        invitation = TenantInvitation(
            tenant_id=tenant_id,
            email=normalized_email,
            role_codes=role_codes,
            token_hash=token_hash,
            expires_at=datetime.datetime.now(datetime.UTC) + datetime.timedelta(hours=INVITATION_EXPIRY_HOURS),
            invited_by_global_user_id=invited_by,
            status="pending",
        )
        db.add(invitation)
        await db.flush()
        return invitation, raw_token

    @classmethod
    async def accept_invitation(
        cls,
        db: AsyncSession,
        *,
        raw_token: str,
        password: str | None = None,
        full_name: str | None = None,
    ) -> TenantMembership:
        """Accept an invitation by raw token. Creates GlobalUser if needed."""
        token_hash = _hash_token(raw_token)
        result = await db.execute(
            select(TenantInvitation).where(
                TenantInvitation.token_hash == token_hash,
                TenantInvitation.deleted_at.is_(None),
            )
        )
        invitation = result.scalar_one_or_none()

        if invitation is None:
            raise ValueError("Invalid invitation token")
        if invitation.status != "pending":
            raise ValueError(f"Invitation is {invitation.status}")
        if invitation.expires_at <= datetime.datetime.now(datetime.UTC):
            invitation.status = "expired"
            await db.flush()
            raise ValueError("Invitation has expired")

        # Find or create GlobalUser
        global_user = await GlobalUserService.get_by_email(db, invitation.email)
        if global_user is None:
            if password is None:
                raise ValueError("Password required for new user")
            global_user = await GlobalUserService.create(
                db,
                email=invitation.email,
                password=password,
                full_name=full_name or invitation.email.split("@")[0],
            )

        # Create or reactivate membership
        existing = await MembershipService.get_membership(
            db, tenant_id=invitation.tenant_id, global_user_id=global_user.id
        )
        if existing is not None:
            if existing.status != MembershipStatus.ACTIVE:
                await MembershipService.activate(db, existing)
            membership = existing
        else:
            membership = await MembershipService.create(
                db,
                tenant_id=invitation.tenant_id,
                global_user_id=global_user.id,
                default_role_code=invitation.role_codes[0] if invitation.role_codes else None,
            )

        invitation.status = "accepted"
        invitation.accepted_at = datetime.datetime.now(datetime.UTC)
        await db.flush()
        return membership

    @classmethod
    async def resend(
        cls,
        db: AsyncSession,
        invitation_id: UUID,
    ) -> tuple[TenantInvitation, str]:
        """Resend creates a new token (invalidates old)."""
        result = await db.execute(
            select(TenantInvitation).where(
                TenantInvitation.id == invitation_id,
                TenantInvitation.deleted_at.is_(None),
            )
        )
        invitation = result.scalar_one_or_none()
        if invitation is None or invitation.status != "pending":
            raise ValueError("Invitation not found or not pending")

        raw_token = secrets.token_urlsafe(TOKEN_BYTES)
        invitation.token_hash = _hash_token(raw_token)
        invitation.expires_at = datetime.datetime.now(datetime.UTC) + datetime.timedelta(hours=INVITATION_EXPIRY_HOURS)
        await db.flush()
        return invitation, raw_token

    @classmethod
    async def revoke(cls, db: AsyncSession, invitation_id: UUID) -> TenantInvitation:
        result = await db.execute(
            select(TenantInvitation).where(
                TenantInvitation.id == invitation_id,
                TenantInvitation.deleted_at.is_(None),
            )
        )
        invitation = result.scalar_one_or_none()
        if invitation is None:
            raise ValueError("Invitation not found")
        if invitation.status != "pending":
            raise ValueError(f"Cannot revoke invitation in status {invitation.status}")
        invitation.status = "revoked"
        await db.flush()
        return invitation

    @classmethod
    async def list_for_tenant(cls, db: AsyncSession, tenant_id: UUID) -> list[TenantInvitation]:
        result = await db.execute(
            select(TenantInvitation).where(
                TenantInvitation.tenant_id == tenant_id,
                TenantInvitation.deleted_at.is_(None),
            ).order_by(TenantInvitation.created_at.desc())
        )
        return list(result.scalars().all())
