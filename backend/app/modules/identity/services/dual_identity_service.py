"""Dual identity layer — bridges legacy FGLC User ↔ GlobalUser (Phase 2.3)."""

from __future__ import annotations

from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core import tenant_flags
from app.models.global_user import GlobalUser
from app.models.legacy_identity_link import LegacyIdentityLink
from app.models.tenant_membership import TenantMembership
from app.models.tenant_management_enums import MembershipStatus, UserStatus
from app.models.user import User

LEGACY_SOURCE_FGLC = "fglc"


class DualIdentityService:
    """Resolves identity across legacy and global user systems."""

    @classmethod
    async def get_global_user_for_legacy(
        cls, db: AsyncSession, legacy_user_id: UUID
    ) -> GlobalUser | None:
        """Find the GlobalUser linked to a legacy FGLC user."""
        if not tenant_flags.global_identity_dual_read():
            return None
        result = await db.execute(
            select(LegacyIdentityLink).where(
                LegacyIdentityLink.legacy_source == LEGACY_SOURCE_FGLC,
                LegacyIdentityLink.legacy_user_id == legacy_user_id,
                LegacyIdentityLink.status == "active",
                LegacyIdentityLink.deleted_at.is_(None),
            )
        )
        link = result.scalar_one_or_none()
        if link is None:
            return None
        return await db.get(GlobalUser, link.global_user_id)

    @classmethod
    async def get_legacy_user_for_global(
        cls, db: AsyncSession, global_user_id: UUID, tenant_id: UUID
    ) -> User | None:
        """Find the legacy FGLC user linked to a GlobalUser in a given tenant."""
        result = await db.execute(
            select(LegacyIdentityLink).where(
                LegacyIdentityLink.global_user_id == global_user_id,
                LegacyIdentityLink.tenant_id == tenant_id,
                LegacyIdentityLink.legacy_source == LEGACY_SOURCE_FGLC,
                LegacyIdentityLink.status == "active",
                LegacyIdentityLink.deleted_at.is_(None),
            )
        )
        link = result.scalar_one_or_none()
        if link is None:
            return None
        return await db.get(User, link.legacy_user_id)

    @classmethod
    async def link_identity(
        cls,
        db: AsyncSession,
        *,
        legacy_user_id: UUID,
        global_user_id: UUID,
        tenant_id: UUID,
        linked_by: UUID | None = None,
    ) -> LegacyIdentityLink:
        """Create a link between legacy user and GlobalUser."""
        link = LegacyIdentityLink(
            legacy_source=LEGACY_SOURCE_FGLC,
            legacy_user_id=legacy_user_id,
            global_user_id=global_user_id,
            tenant_id=tenant_id,
            linked_by=linked_by,
            status="active",
        )
        db.add(link)
        await db.flush()
        return link

    @classmethod
    async def get_link(
        cls, db: AsyncSession, *, legacy_user_id: UUID
    ) -> LegacyIdentityLink | None:
        result = await db.execute(
            select(LegacyIdentityLink).where(
                LegacyIdentityLink.legacy_source == LEGACY_SOURCE_FGLC,
                LegacyIdentityLink.legacy_user_id == legacy_user_id,
                LegacyIdentityLink.deleted_at.is_(None),
            )
        )
        return result.scalar_one_or_none()

    @classmethod
    async def resolve_membership_for_legacy_login(
        cls,
        db: AsyncSession,
        legacy_user: User,
    ) -> TenantMembership | None:
        """After legacy login succeeds, find or report the membership."""
        global_user = await cls.get_global_user_for_legacy(db, legacy_user.id)
        if global_user is None:
            return None
        result = await db.execute(
            select(TenantMembership).where(
                TenantMembership.global_user_id == global_user.id,
                TenantMembership.tenant_id == legacy_user.tenant_id,
                TenantMembership.status == MembershipStatus.ACTIVE,
                TenantMembership.deleted_at.is_(None),
            )
        )
        return result.scalar_one_or_none()
