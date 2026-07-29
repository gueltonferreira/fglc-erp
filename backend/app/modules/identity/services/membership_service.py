"""TenantMembership service — access, roles, lifecycle (Phase 2.3)."""

from __future__ import annotations

import datetime
from uuid import UUID

from sqlalchemy import select, and_
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.tenant import Tenant
from app.models.tenant_membership import TenantMembership
from app.models.tenant_rbac import MembershipRole, TenantRole
from app.models.tenant_management_enums import MembershipStatus, TenantStatus, UserStatus
from app.models.global_user import GlobalUser


class MembershipService:

    @classmethod
    async def create(
        cls,
        db: AsyncSession,
        *,
        tenant_id: UUID,
        global_user_id: UUID,
        is_owner: bool = False,
        default_role_code: str | None = None,
        status: str = MembershipStatus.ACTIVE,
    ) -> TenantMembership:
        membership = TenantMembership(
            tenant_id=tenant_id,
            global_user_id=global_user_id,
            is_owner=is_owner,
            default_role_code=default_role_code,
            status=status,
            joined_at=datetime.datetime.now(datetime.UTC) if status == MembershipStatus.ACTIVE else None,
            invited_at=datetime.datetime.now(datetime.UTC) if status == MembershipStatus.INVITED else None,
        )
        db.add(membership)
        await db.flush()
        return membership

    @classmethod
    async def get_by_id(cls, db: AsyncSession, membership_id: UUID) -> TenantMembership | None:
        result = await db.execute(
            select(TenantMembership).where(
                TenantMembership.id == membership_id,
                TenantMembership.deleted_at.is_(None),
            )
        )
        return result.scalar_one_or_none()

    @classmethod
    async def get_membership(
        cls, db: AsyncSession, *, tenant_id: UUID, global_user_id: UUID
    ) -> TenantMembership | None:
        result = await db.execute(
            select(TenantMembership).where(
                TenantMembership.tenant_id == tenant_id,
                TenantMembership.global_user_id == global_user_id,
                TenantMembership.deleted_at.is_(None),
            )
        )
        return result.scalar_one_or_none()

    @classmethod
    async def list_user_tenants(cls, db: AsyncSession, global_user_id: UUID) -> list[TenantMembership]:
        result = await db.execute(
            select(TenantMembership).where(
                TenantMembership.global_user_id == global_user_id,
                TenantMembership.status == MembershipStatus.ACTIVE,
                TenantMembership.deleted_at.is_(None),
            )
        )
        return list(result.scalars().all())

    @classmethod
    async def list_tenant_members(cls, db: AsyncSession, tenant_id: UUID) -> list[TenantMembership]:
        result = await db.execute(
            select(TenantMembership).where(
                TenantMembership.tenant_id == tenant_id,
                TenantMembership.deleted_at.is_(None),
            )
        )
        return list(result.scalars().all())

    @classmethod
    async def activate(cls, db: AsyncSession, membership: TenantMembership) -> TenantMembership:
        membership.status = MembershipStatus.ACTIVE
        membership.joined_at = membership.joined_at or datetime.datetime.now(datetime.UTC)
        membership.suspended_at = None
        await db.flush()
        return membership

    @classmethod
    async def suspend(cls, db: AsyncSession, membership: TenantMembership) -> TenantMembership:
        membership.status = MembershipStatus.DISABLED
        membership.suspended_at = datetime.datetime.now(datetime.UTC)
        await db.flush()
        return membership

    @classmethod
    async def terminate(cls, db: AsyncSession, membership: TenantMembership) -> TenantMembership:
        membership.status = MembershipStatus.DISABLED
        membership.terminated_at = datetime.datetime.now(datetime.UTC)
        membership.is_owner = False
        await db.flush()
        return membership

    @classmethod
    async def set_owner(cls, db: AsyncSession, membership: TenantMembership) -> TenantMembership:
        membership.is_owner = True
        await db.flush()
        return membership

    @classmethod
    async def remove_owner(cls, db: AsyncSession, membership: TenantMembership) -> TenantMembership:
        membership.is_owner = False
        await db.flush()
        return membership

    @classmethod
    async def has_access(cls, db: AsyncSession, *, tenant_id: UUID, global_user_id: UUID) -> bool:
        """Check whether user has active membership in tenant."""
        membership = await cls.get_membership(db, tenant_id=tenant_id, global_user_id=global_user_id)
        if membership is None or membership.status != MembershipStatus.ACTIVE:
            return False
        user = await db.get(GlobalUser, global_user_id)
        if user is None or user.status != UserStatus.ACTIVE:
            return False
        tenant = await db.get(Tenant, tenant_id)
        if tenant is None or tenant.status in (TenantStatus.TERMINATED, TenantStatus.SUSPENDED):
            return False
        return True

    @classmethod
    async def assign_role(
        cls, db: AsyncSession, *, membership_id: UUID, tenant_role_id: UUID
    ) -> MembershipRole:
        role_assignment = MembershipRole(
            membership_id=membership_id,
            tenant_role_id=tenant_role_id,
            is_active=True,
        )
        db.add(role_assignment)
        await db.flush()
        return role_assignment

    @classmethod
    async def remove_role(
        cls, db: AsyncSession, *, membership_id: UUID, tenant_role_id: UUID
    ) -> None:
        result = await db.execute(
            select(MembershipRole).where(
                MembershipRole.membership_id == membership_id,
                MembershipRole.tenant_role_id == tenant_role_id,
                MembershipRole.deleted_at.is_(None),
            )
        )
        role_assign = result.scalar_one_or_none()
        if role_assign:
            role_assign.deleted_at = datetime.datetime.now(datetime.UTC)
            await db.flush()
