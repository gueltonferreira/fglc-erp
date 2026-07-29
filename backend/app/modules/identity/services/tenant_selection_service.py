"""Tenant selection/switching service (Phase 2.3)."""

from __future__ import annotations

from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core import tenant_flags
from app.core.security import create_access_token, create_refresh_token
from app.models.global_user import GlobalUser
from app.models.tenant import Tenant
from app.models.tenant_membership import TenantMembership
from app.models.tenant_management_enums import MembershipStatus, TenantStatus
from app.modules.identity.services.membership_rbac_service import MembershipRBACService


class TenantSelectionService:

    @classmethod
    async def list_available_tenants(
        cls, db: AsyncSession, global_user_id: UUID
    ) -> list[dict]:
        """List tenants where user has active membership."""
        result = await db.execute(
            select(TenantMembership, Tenant)
            .join(Tenant, Tenant.id == TenantMembership.tenant_id)
            .where(
                TenantMembership.global_user_id == global_user_id,
                TenantMembership.status == MembershipStatus.ACTIVE,
                TenantMembership.deleted_at.is_(None),
                Tenant.deleted_at.is_(None),
                Tenant.status.notin_([TenantStatus.TERMINATED]),
            )
        )
        rows = result.all()
        return [
            {
                "tenant_id": str(m.tenant_id),
                "tenant_name": t.name,
                "tenant_slug": t.slug,
                "membership_id": str(m.id),
                "is_owner": m.is_owner,
                "role_code": m.default_role_code,
            }
            for m, t in rows
        ]

    @classmethod
    async def select_tenant(
        cls,
        db: AsyncSession,
        *,
        global_user_id: UUID,
        tenant_id: UUID,
    ) -> dict:
        """Select a tenant and produce token claims context."""
        result = await db.execute(
            select(TenantMembership).where(
                TenantMembership.global_user_id == global_user_id,
                TenantMembership.tenant_id == tenant_id,
                TenantMembership.status == MembershipStatus.ACTIVE,
                TenantMembership.deleted_at.is_(None),
            )
        )
        membership = result.scalar_one_or_none()
        if membership is None:
            raise PermissionError("No active membership for this tenant")

        tenant = await db.get(Tenant, tenant_id)
        if tenant is None or tenant.status in (TenantStatus.TERMINATED,):
            raise PermissionError("Tenant not accessible")
        if tenant.status == TenantStatus.SUSPENDED:
            raise PermissionError("Tenant is suspended")

        permissions = await MembershipRBACService.get_effective_tenant_permissions(db, membership.id)

        return {
            "global_user_id": str(global_user_id),
            "tenant_id": str(tenant_id),
            "tenant_slug": tenant.slug,
            "membership_id": str(membership.id),
            "role_code": membership.default_role_code,
            "permissions": permissions,
            "is_owner": membership.is_owner,
        }

    @classmethod
    async def build_tenant_tokens(
        cls,
        db: AsyncSession,
        *,
        global_user_id: UUID,
        tenant_id: UUID,
    ) -> dict:
        """Build access+refresh tokens for a specific tenant context."""
        ctx = await cls.select_tenant(db, global_user_id=global_user_id, tenant_id=tenant_id)

        access_token = create_access_token(
            ctx["global_user_id"],
            role=ctx["role_code"],
            permissions=ctx["permissions"],
            tenant_id=ctx["tenant_id"],
            tenant_slug=ctx["tenant_slug"],
        )
        refresh_token = create_refresh_token(
            ctx["global_user_id"],
            tenant_id=ctx["tenant_id"],
        )

        return {
            "access_token": access_token,
            "refresh_token": refresh_token,
            "token_type": "bearer",
            "tenant_id": ctx["tenant_id"],
            "tenant_slug": ctx["tenant_slug"],
            "membership_id": ctx["membership_id"],
            "role": ctx["role_code"],
            "permissions": ctx["permissions"],
        }

    @classmethod
    async def switch_tenant(
        cls,
        db: AsyncSession,
        *,
        global_user_id: UUID,
        target_tenant_id: UUID,
    ) -> dict:
        """Switch to a different tenant. Requires ALLOW_TENANT_SWITCHING flag."""
        if not tenant_flags.allow_tenant_switching():
            raise PermissionError("Tenant switching is not enabled")
        return await cls.build_tenant_tokens(db, global_user_id=global_user_id, tenant_id=target_tenant_id)
