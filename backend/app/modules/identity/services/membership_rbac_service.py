"""Membership RBAC helpers — permission resolution for tenant context (Phase 2.3)."""

from __future__ import annotations

from uuid import UUID

from sqlalchemy import select, and_
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.tenant_membership import TenantMembership
from app.models.tenant_rbac import MembershipRole, TenantRole, TenantPermission, TenantRolePermission
from app.models.tenant_management_enums import MembershipStatus


class MembershipRBACService:

    @classmethod
    async def get_membership_roles(
        cls, db: AsyncSession, membership_id: UUID
    ) -> list[TenantRole]:
        result = await db.execute(
            select(TenantRole)
            .join(MembershipRole, MembershipRole.tenant_role_id == TenantRole.id)
            .where(
                MembershipRole.membership_id == membership_id,
                MembershipRole.is_active.is_(True),
                MembershipRole.deleted_at.is_(None),
                TenantRole.is_active.is_(True),
                TenantRole.deleted_at.is_(None),
            )
        )
        return list(result.scalars().all())

    @classmethod
    async def get_effective_tenant_permissions(
        cls, db: AsyncSession, membership_id: UUID
    ) -> list[str]:
        """Return list of permission codes (namespace.code) for a membership."""
        result = await db.execute(
            select(TenantPermission.namespace, TenantPermission.code)
            .join(TenantRolePermission, TenantRolePermission.tenant_permission_id == TenantPermission.id)
            .join(TenantRole, TenantRole.id == TenantRolePermission.tenant_role_id)
            .join(MembershipRole, MembershipRole.tenant_role_id == TenantRole.id)
            .where(
                MembershipRole.membership_id == membership_id,
                MembershipRole.is_active.is_(True),
                MembershipRole.deleted_at.is_(None),
                TenantRole.is_active.is_(True),
                TenantRole.deleted_at.is_(None),
                TenantPermission.is_active.is_(True),
                TenantPermission.deleted_at.is_(None),
                TenantRolePermission.deleted_at.is_(None),
            )
        )
        return [f"{row.namespace}.{row.code}" for row in result.all()]

    @classmethod
    async def membership_has_permission(
        cls, db: AsyncSession, membership_id: UUID, permission_code: str
    ) -> bool:
        perms = await cls.get_effective_tenant_permissions(db, membership_id)
        return permission_code in perms

    @classmethod
    async def require_membership(
        cls, db: AsyncSession, *, tenant_id: UUID, global_user_id: UUID
    ) -> TenantMembership:
        """Get active membership or raise."""
        result = await db.execute(
            select(TenantMembership).where(
                TenantMembership.tenant_id == tenant_id,
                TenantMembership.global_user_id == global_user_id,
                TenantMembership.status == MembershipStatus.ACTIVE,
                TenantMembership.deleted_at.is_(None),
            )
        )
        membership = result.scalar_one_or_none()
        if membership is None:
            raise PermissionError("Active membership required")
        return membership
