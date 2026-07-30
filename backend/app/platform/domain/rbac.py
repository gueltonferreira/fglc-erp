"""Tenant-aware domain RBAC (Phase 2.5).

Combines:
- existing FGLC ``data_scope`` (own-data vs company-wide)
- membership RBAC helpers from Phase 2.3 (when global identity is linked)

Does not replace FGLC ``require_permission`` — additive for new domain paths.
"""

from __future__ import annotations

from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.data_scope import (
    can_view_company_commercial,
    can_view_company_finance,
    is_own_data_scoped,
)
from app.core import tenant_flags
from app.modules.identity.services.dual_identity_service import DualIdentityService
from app.modules.identity.services.membership_rbac_service import MembershipRBACService
from app.modules.identity.services.membership_service import MembershipService


class DomainTenantRBAC:
    """Authorization helpers for tenant-scoped domain operations."""

    @staticmethod
    def own_data_only(auth) -> bool:
        return is_own_data_scoped(auth)

    @staticmethod
    def company_commercial(auth) -> bool:
        return can_view_company_commercial(auth)

    @staticmethod
    def company_finance(auth) -> bool:
        return can_view_company_finance(auth)

    @classmethod
    async def membership_permissions(
        cls,
        db: AsyncSession,
        *,
        legacy_user_id: UUID,
        tenant_id: UUID,
    ) -> list[str]:
        """Effective tenant permissions when dual-read identity link exists; else []."""
        if not tenant_flags.global_identity_dual_read():
            return []
        global_user = await DualIdentityService.get_global_user_for_legacy(db, legacy_user_id)
        if global_user is None:
            return []
        membership = await MembershipService.get_membership(
            db, tenant_id=tenant_id, global_user_id=global_user.id
        )
        if membership is None:
            return []
        return await MembershipRBACService.get_effective_tenant_permissions(db, membership.id)

    @classmethod
    async def require_active_membership_if_enforced(
        cls,
        db: AsyncSession,
        *,
        legacy_user_id: UUID,
        tenant_id: UUID,
    ) -> bool:
        """Return True if access allowed.

        When ``REQUIRE_ACTIVE_MEMBERSHIP`` is false (default), always True (FGLC compat).
        When true, requires active membership via identity link.
        """
        if not tenant_flags.require_active_membership():
            return True
        global_user = await DualIdentityService.get_global_user_for_legacy(db, legacy_user_id)
        if global_user is None:
            return False
        return await MembershipService.has_access(
            db, tenant_id=tenant_id, global_user_id=global_user.id
        )
