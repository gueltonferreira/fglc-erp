"""Phase 2.3 — Global Identity and Membership tests (35+ tests)."""

from __future__ import annotations

import asyncio
import datetime
import uuid

import pytest
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import AsyncSessionLocal
from app.core.security import get_password_hash, verify_password
from app.models.global_user import GlobalUser
from app.models.legacy_identity_link import LegacyIdentityLink
from app.models.tenant import Tenant
from app.models.tenant_invitation import TenantInvitation
from app.models.tenant_membership import TenantMembership
from app.models.tenant_rbac import MembershipRole, TenantRole, TenantPermission, TenantRolePermission
from app.models.tenant_management_enums import (
    MembershipStatus,
    TenantStatus,
    UserStatus,
)
from app.modules.identity.services.global_user_service import (
    GlobalUserService,
    MAX_FAILED_ATTEMPTS,
)
from app.modules.identity.services.membership_service import MembershipService
from app.modules.identity.services.invitation_service import InvitationService, _hash_token
from app.modules.identity.services.dual_identity_service import DualIdentityService
from app.modules.identity.services.membership_rbac_service import MembershipRBACService
from app.modules.identity.services.tenant_selection_service import TenantSelectionService


async def _db() -> AsyncSession:
    return AsyncSessionLocal()


def _unique(prefix: str = "") -> str:
    return f"{prefix}{uuid.uuid4().hex[:12]}"


async def _create_tenant(db: AsyncSession) -> Tenant:
    t = Tenant(
        name=f"Test Tenant {_unique()}",
        slug=_unique("slug-"),
        status=TenantStatus.ACTIVE,
        public_id=_unique("pub-"),
        country_code="MZ",
        timezone="Africa/Maputo",
        locale="pt-MZ",
        currency="MZN",
        is_active=True,
    )
    db.add(t)
    await db.flush()
    return t


async def _create_global_user(db: AsyncSession, email: str | None = None) -> GlobalUser:
    return await GlobalUserService.create(
        db,
        email=email or f"{_unique('u-')}@test.com",
        password="TestPass123!",
        full_name="Test User",
    )


# ═══════════════════════════════════════════════════════════════════════════════
# 1-5: GlobalUser Service — basic CRUD and uniqueness
# ═══════════════════════════════════════════════════════════════════════════════


@pytest.mark.asyncio
async def test_1_create_global_user_normalizes_email():
    db = await _db()
    try:
        user = await GlobalUserService.create(
            db, email="  Test@EXAMPLE.com  ", password="pass123", full_name="Norm"
        )
        assert user.email == "test@example.com"
        assert user.status == UserStatus.ACTIVE
        await db.rollback()
    finally:
        await db.close()


@pytest.mark.asyncio
async def test_2_unique_email_constraint():
    db = await _db()
    try:
        email = f"{_unique()}@dup.com"
        await GlobalUserService.create(db, email=email, password="p1", full_name="A")
        await db.flush()
        with pytest.raises(IntegrityError):
            await GlobalUserService.create(db, email=email, password="p2", full_name="B")
            await db.flush()
        await db.rollback()
    finally:
        await db.close()


@pytest.mark.asyncio
async def test_3_get_by_email_case_insensitive():
    db = await _db()
    try:
        email = f"{_unique()}@case.com"
        user = await GlobalUserService.create(db, email=email, password="p", full_name="C")
        await db.flush()
        found = await GlobalUserService.get_by_email(db, email.upper())
        assert found is not None
        assert found.id == user.id
        await db.rollback()
    finally:
        await db.close()


@pytest.mark.asyncio
async def test_4_authenticate_success():
    db = await _db()
    try:
        email = f"{_unique()}@auth.com"
        await GlobalUserService.create(db, email=email, password="correct", full_name="Auth")
        await db.flush()
        result = await GlobalUserService.authenticate(db, email, "correct")
        assert result is not None
        assert result.last_login_at is not None
        await db.rollback()
    finally:
        await db.close()


@pytest.mark.asyncio
async def test_5_authenticate_wrong_password():
    db = await _db()
    try:
        email = f"{_unique()}@wrong.com"
        await GlobalUserService.create(db, email=email, password="correct", full_name="W")
        await db.flush()
        result = await GlobalUserService.authenticate(db, email, "wrong")
        assert result is None
        await db.rollback()
    finally:
        await db.close()


# ═══════════════════════════════════════════════════════════════════════════════
# 6-10: User status management and lockout
# ═══════════════════════════════════════════════════════════════════════════════


@pytest.mark.asyncio
async def test_6_lockout_after_max_attempts():
    db = await _db()
    try:
        email = f"{_unique()}@lock.com"
        user = await GlobalUserService.create(db, email=email, password="p", full_name="L")
        await db.flush()
        for _ in range(MAX_FAILED_ATTEMPTS):
            await GlobalUserService.record_failed_login(db, user)
        assert user.locked_until is not None
        assert GlobalUserService.is_locked(user)
        await db.rollback()
    finally:
        await db.close()


@pytest.mark.asyncio
async def test_7_locked_user_cannot_authenticate():
    db = await _db()
    try:
        email = f"{_unique()}@locked.com"
        user = await GlobalUserService.create(db, email=email, password="p", full_name="L")
        await db.flush()
        user.locked_until = datetime.datetime.now(datetime.UTC) + datetime.timedelta(hours=1)
        await db.flush()
        result = await GlobalUserService.authenticate(db, email, "p")
        assert result is None
        await db.rollback()
    finally:
        await db.close()


@pytest.mark.asyncio
async def test_8_suspend_user():
    db = await _db()
    try:
        user = await _create_global_user(db)
        await db.flush()
        user = await GlobalUserService.suspend(db, user)
        assert user.status == UserStatus.DISABLED
        await db.rollback()
    finally:
        await db.close()


@pytest.mark.asyncio
async def test_9_suspended_user_cannot_authenticate():
    db = await _db()
    try:
        email = f"{_unique()}@susp.com"
        user = await GlobalUserService.create(db, email=email, password="p", full_name="S")
        await db.flush()
        await GlobalUserService.suspend(db, user)
        result = await GlobalUserService.authenticate(db, email, "p")
        assert result is None
        await db.rollback()
    finally:
        await db.close()


@pytest.mark.asyncio
async def test_10_unlock_user():
    db = await _db()
    try:
        user = await _create_global_user(db)
        await db.flush()
        user.locked_until = datetime.datetime.now(datetime.UTC) + datetime.timedelta(hours=1)
        user.failed_login_attempts = 5
        await db.flush()
        user = await GlobalUserService.unlock(db, user)
        assert user.locked_until is None
        assert user.failed_login_attempts == 0
        await db.rollback()
    finally:
        await db.close()


# ═══════════════════════════════════════════════════════════════════════════════
# 11-16: Membership — CRUD, uniqueness, multi-tenancy
# ═══════════════════════════════════════════════════════════════════════════════


@pytest.mark.asyncio
async def test_11_create_membership():
    db = await _db()
    try:
        tenant = await _create_tenant(db)
        user = await _create_global_user(db)
        await db.flush()
        m = await MembershipService.create(db, tenant_id=tenant.id, global_user_id=user.id)
        assert m.status == MembershipStatus.ACTIVE
        assert m.joined_at is not None
        await db.rollback()
    finally:
        await db.close()


@pytest.mark.asyncio
async def test_12_unique_membership_per_tenant():
    db = await _db()
    try:
        tenant = await _create_tenant(db)
        user = await _create_global_user(db)
        await db.flush()
        await MembershipService.create(db, tenant_id=tenant.id, global_user_id=user.id)
        await db.flush()
        with pytest.raises(IntegrityError):
            await MembershipService.create(db, tenant_id=tenant.id, global_user_id=user.id)
            await db.flush()
        await db.rollback()
    finally:
        await db.close()


@pytest.mark.asyncio
async def test_13_user_can_belong_to_multiple_tenants():
    db = await _db()
    try:
        t1 = await _create_tenant(db)
        t2 = await _create_tenant(db)
        user = await _create_global_user(db)
        await db.flush()
        m1 = await MembershipService.create(db, tenant_id=t1.id, global_user_id=user.id)
        m2 = await MembershipService.create(db, tenant_id=t2.id, global_user_id=user.id)
        await db.flush()
        tenants = await MembershipService.list_user_tenants(db, user.id)
        assert len(tenants) == 2
        await db.rollback()
    finally:
        await db.close()


@pytest.mark.asyncio
async def test_14_inactive_membership_denies_access():
    db = await _db()
    try:
        tenant = await _create_tenant(db)
        user = await _create_global_user(db)
        await db.flush()
        m = await MembershipService.create(db, tenant_id=tenant.id, global_user_id=user.id)
        await MembershipService.suspend(db, m)
        await db.flush()
        has = await MembershipService.has_access(db, tenant_id=tenant.id, global_user_id=user.id)
        assert has is False
        await db.rollback()
    finally:
        await db.close()


@pytest.mark.asyncio
async def test_15_globally_suspended_user_no_tenant_access():
    db = await _db()
    try:
        tenant = await _create_tenant(db)
        user = await _create_global_user(db)
        await db.flush()
        await MembershipService.create(db, tenant_id=tenant.id, global_user_id=user.id)
        await db.flush()
        await GlobalUserService.suspend(db, user)
        await db.flush()
        has = await MembershipService.has_access(db, tenant_id=tenant.id, global_user_id=user.id)
        assert has is False
        await db.rollback()
    finally:
        await db.close()


@pytest.mark.asyncio
async def test_16_terminated_membership():
    db = await _db()
    try:
        tenant = await _create_tenant(db)
        user = await _create_global_user(db)
        await db.flush()
        m = await MembershipService.create(db, tenant_id=tenant.id, global_user_id=user.id)
        await MembershipService.terminate(db, m)
        await db.flush()
        has = await MembershipService.has_access(db, tenant_id=tenant.id, global_user_id=user.id)
        assert has is False
        await db.rollback()
    finally:
        await db.close()


# ═══════════════════════════════════════════════════════════════════════════════
# 17-20: RBAC isolation
# ═══════════════════════════════════════════════════════════════════════════════


@pytest.mark.asyncio
async def test_17_membership_rbac_no_cross_tenant():
    """DB trigger blocks assigning a role from a different tenant."""
    db = await _db()
    try:
        t1 = await _create_tenant(db)
        t2 = await _create_tenant(db)
        user = await _create_global_user(db)
        await db.flush()

        role = TenantRole(tenant_id=t1.id, code="admin", name="Admin")
        db.add(role)
        await db.flush()

        m = await MembershipService.create(db, tenant_id=t2.id, global_user_id=user.id)
        await db.flush()

        # DB trigger enforces same-tenant constraint
        from sqlalchemy.exc import DBAPIError
        with pytest.raises(DBAPIError, match="same tenant"):
            await MembershipService.assign_role(db, membership_id=m.id, tenant_role_id=role.id)
            await db.flush()
        await db.rollback()
    finally:
        await db.close()


@pytest.mark.asyncio
async def test_18_get_effective_permissions():
    db = await _db()
    try:
        tenant = await _create_tenant(db)
        user = await _create_global_user(db)
        await db.flush()

        role = TenantRole(tenant_id=tenant.id, code="manager", name="Manager")
        perm = TenantPermission(tenant_id=tenant.id, namespace="finance", code="read", name="Finance Read")
        db.add_all([role, perm])
        await db.flush()
        db.add(TenantRolePermission(tenant_role_id=role.id, tenant_permission_id=perm.id))
        await db.flush()

        m = await MembershipService.create(db, tenant_id=tenant.id, global_user_id=user.id)
        await MembershipService.assign_role(db, membership_id=m.id, tenant_role_id=role.id)
        await db.flush()

        perms = await MembershipRBACService.get_effective_tenant_permissions(db, m.id)
        assert "finance.read" in perms
        await db.rollback()
    finally:
        await db.close()


@pytest.mark.asyncio
async def test_19_membership_has_permission():
    db = await _db()
    try:
        tenant = await _create_tenant(db)
        user = await _create_global_user(db)
        await db.flush()

        role = TenantRole(tenant_id=tenant.id, code="viewer", name="Viewer")
        perm = TenantPermission(tenant_id=tenant.id, namespace="lots", code="view", name="Lots View")
        db.add_all([role, perm])
        await db.flush()
        db.add(TenantRolePermission(tenant_role_id=role.id, tenant_permission_id=perm.id))
        await db.flush()

        m = await MembershipService.create(db, tenant_id=tenant.id, global_user_id=user.id)
        await MembershipService.assign_role(db, membership_id=m.id, tenant_role_id=role.id)
        await db.flush()

        assert await MembershipRBACService.membership_has_permission(db, m.id, "lots.view")
        assert not await MembershipRBACService.membership_has_permission(db, m.id, "lots.delete")
        await db.rollback()
    finally:
        await db.close()


@pytest.mark.asyncio
async def test_20_require_membership_raises():
    db = await _db()
    try:
        tenant = await _create_tenant(db)
        random_user_id = uuid.uuid4()
        await db.flush()
        with pytest.raises(PermissionError):
            await MembershipRBACService.require_membership(
                db, tenant_id=tenant.id, global_user_id=random_user_id
            )
        await db.rollback()
    finally:
        await db.close()


# ═══════════════════════════════════════════════════════════════════════════════
# 21-26: Invitation flow
# ═══════════════════════════════════════════════════════════════════════════════


@pytest.mark.asyncio
async def test_21_create_invitation():
    db = await _db()
    try:
        tenant = await _create_tenant(db)
        await db.flush()
        inv, token = await InvitationService.create_invitation(
            db, tenant_id=tenant.id, email="invite@test.com", role_codes=["admin"]
        )
        assert inv.status == "pending"
        assert inv.token_hash == _hash_token(token)
        await db.rollback()
    finally:
        await db.close()


@pytest.mark.asyncio
async def test_22_accept_invitation_creates_user():
    db = await _db()
    try:
        tenant = await _create_tenant(db)
        await db.flush()
        email = f"{_unique()}@newinv.com"
        inv, token = await InvitationService.create_invitation(
            db, tenant_id=tenant.id, email=email
        )
        await db.flush()
        membership = await InvitationService.accept_invitation(
            db, raw_token=token, password="NewPass123", full_name="New User"
        )
        assert membership.status == MembershipStatus.ACTIVE
        # Verify user created
        user = await GlobalUserService.get_by_email(db, email)
        assert user is not None
        await db.rollback()
    finally:
        await db.close()


@pytest.mark.asyncio
async def test_23_accept_invitation_existing_user():
    db = await _db()
    try:
        tenant = await _create_tenant(db)
        email = f"{_unique()}@exist.com"
        user = await GlobalUserService.create(db, email=email, password="p", full_name="E")
        await db.flush()
        inv, token = await InvitationService.create_invitation(
            db, tenant_id=tenant.id, email=email
        )
        await db.flush()
        membership = await InvitationService.accept_invitation(db, raw_token=token)
        assert membership.global_user_id == user.id
        await db.rollback()
    finally:
        await db.close()


@pytest.mark.asyncio
async def test_24_expired_invitation_rejected():
    db = await _db()
    try:
        tenant = await _create_tenant(db)
        await db.flush()
        inv, token = await InvitationService.create_invitation(
            db, tenant_id=tenant.id, email=f"{_unique()}@exp.com"
        )
        inv.expires_at = datetime.datetime.now(datetime.UTC) - datetime.timedelta(hours=1)
        await db.flush()
        with pytest.raises(ValueError, match="expired"):
            await InvitationService.accept_invitation(db, raw_token=token, password="p")
        await db.rollback()
    finally:
        await db.close()


@pytest.mark.asyncio
async def test_25_revoked_invitation_rejected():
    db = await _db()
    try:
        tenant = await _create_tenant(db)
        await db.flush()
        inv, token = await InvitationService.create_invitation(
            db, tenant_id=tenant.id, email=f"{_unique()}@rev.com"
        )
        await db.flush()
        await InvitationService.revoke(db, inv.id)
        await db.flush()
        with pytest.raises(ValueError, match="revoked"):
            await InvitationService.accept_invitation(db, raw_token=token, password="p")
        await db.rollback()
    finally:
        await db.close()


@pytest.mark.asyncio
async def test_26_resend_invalidates_old_token():
    db = await _db()
    try:
        tenant = await _create_tenant(db)
        await db.flush()
        inv, old_token = await InvitationService.create_invitation(
            db, tenant_id=tenant.id, email=f"{_unique()}@resend.com"
        )
        await db.flush()
        _, new_token = await InvitationService.resend(db, inv.id)
        await db.flush()
        assert old_token != new_token
        with pytest.raises(ValueError, match="Invalid"):
            await InvitationService.accept_invitation(db, raw_token=old_token, password="p")
        await db.rollback()
    finally:
        await db.close()


# ═══════════════════════════════════════════════════════════════════════════════
# 27-30: Identity linking and dual-read
# ═══════════════════════════════════════════════════════════════════════════════


@pytest.mark.asyncio
async def test_27_link_identity():
    db = await _db()
    try:
        tenant = await _create_tenant(db)
        user = await _create_global_user(db)
        legacy_user_id = uuid.uuid4()
        await db.flush()
        link = await DualIdentityService.link_identity(
            db,
            legacy_user_id=legacy_user_id,
            global_user_id=user.id,
            tenant_id=tenant.id,
        )
        assert link.status == "active"
        await db.rollback()
    finally:
        await db.close()


@pytest.mark.asyncio
async def test_28_unique_link_per_source_user():
    db = await _db()
    try:
        tenant = await _create_tenant(db)
        user1 = await _create_global_user(db)
        user2 = await _create_global_user(db)
        legacy_id = uuid.uuid4()
        await db.flush()
        await DualIdentityService.link_identity(
            db, legacy_user_id=legacy_id, global_user_id=user1.id, tenant_id=tenant.id
        )
        await db.flush()
        with pytest.raises(IntegrityError):
            await DualIdentityService.link_identity(
                db, legacy_user_id=legacy_id, global_user_id=user2.id, tenant_id=tenant.id
            )
            await db.flush()
        await db.rollback()
    finally:
        await db.close()


@pytest.mark.asyncio
async def test_29_get_global_user_for_legacy():
    db = await _db()
    try:
        tenant = await _create_tenant(db)
        user = await _create_global_user(db)
        legacy_id = uuid.uuid4()
        await db.flush()
        await DualIdentityService.link_identity(
            db, legacy_user_id=legacy_id, global_user_id=user.id, tenant_id=tenant.id
        )
        await db.flush()
        found = await DualIdentityService.get_global_user_for_legacy(db, legacy_id)
        assert found is not None
        assert found.id == user.id
        await db.rollback()
    finally:
        await db.close()


@pytest.mark.asyncio
async def test_30_dual_read_disabled_returns_none(monkeypatch):
    db = await _db()
    try:
        from app.core import tenant_flags
        monkeypatch.setattr(tenant_flags, "global_identity_dual_read", lambda: False)
        result = await DualIdentityService.get_global_user_for_legacy(db, uuid.uuid4())
        assert result is None
        await db.rollback()
    finally:
        await db.close()


# ═══════════════════════════════════════════════════════════════════════════════
# 31-33: Tenant selection and switching
# ═══════════════════════════════════════════════════════════════════════════════


@pytest.mark.asyncio
async def test_31_list_available_tenants():
    db = await _db()
    try:
        t1 = await _create_tenant(db)
        t2 = await _create_tenant(db)
        user = await _create_global_user(db)
        await db.flush()
        await MembershipService.create(db, tenant_id=t1.id, global_user_id=user.id)
        await MembershipService.create(db, tenant_id=t2.id, global_user_id=user.id)
        await db.flush()
        tenants = await TenantSelectionService.list_available_tenants(db, user.id)
        assert len(tenants) == 2
        await db.rollback()
    finally:
        await db.close()


@pytest.mark.asyncio
async def test_32_select_tenant_no_membership():
    db = await _db()
    try:
        tenant = await _create_tenant(db)
        user = await _create_global_user(db)
        await db.flush()
        with pytest.raises(PermissionError):
            await TenantSelectionService.select_tenant(
                db, global_user_id=user.id, tenant_id=tenant.id
            )
        await db.rollback()
    finally:
        await db.close()


@pytest.mark.asyncio
async def test_33_switch_tenant_disabled(monkeypatch):
    db = await _db()
    try:
        from app.core import tenant_flags
        monkeypatch.setattr(tenant_flags, "allow_tenant_switching", lambda: False)
        with pytest.raises(PermissionError, match="not enabled"):
            await TenantSelectionService.switch_tenant(
                db, global_user_id=uuid.uuid4(), target_tenant_id=uuid.uuid4()
            )
        await db.rollback()
    finally:
        await db.close()


# ═══════════════════════════════════════════════════════════════════════════════
# 34-35: JWT claims and feature flags
# ═══════════════════════════════════════════════════════════════════════════════


@pytest.mark.asyncio
async def test_34_build_tenant_tokens():
    db = await _db()
    try:
        tenant = await _create_tenant(db)
        user = await _create_global_user(db)
        await db.flush()
        await MembershipService.create(db, tenant_id=tenant.id, global_user_id=user.id)
        await db.flush()
        tokens = await TenantSelectionService.build_tenant_tokens(
            db, global_user_id=user.id, tenant_id=tenant.id
        )
        assert "access_token" in tokens
        assert "refresh_token" in tokens
        assert tokens["tenant_id"] == str(tenant.id)
        await db.rollback()
    finally:
        await db.close()


def test_35_feature_flags_defaults():
    from app.core import tenant_flags as tf

    # Phase 2.3 flags should be accessible
    assert isinstance(tf.global_identity_enabled(), bool)
    assert isinstance(tf.global_identity_dual_read(), bool)
    assert isinstance(tf.global_identity_dual_write(), bool)
    assert isinstance(tf.global_identity_login_enabled(), bool)
    assert isinstance(tf.legacy_user_fallback_enabled(), bool)
    assert isinstance(tf.require_active_membership(), bool)
    assert isinstance(tf.allow_tenant_switching(), bool)


# ═══════════════════════════════════════════════════════════════════════════════
# 36-37: Additional coverage — soft delete and email verified
# ═══════════════════════════════════════════════════════════════════════════════


@pytest.mark.asyncio
async def test_36_soft_delete_user():
    db = await _db()
    try:
        user = await _create_global_user(db)
        await db.flush()
        uid = user.id
        await GlobalUserService.soft_delete(db, user)
        await db.flush()
        found = await GlobalUserService.get_by_id(db, uid)
        assert found is None
        await db.rollback()
    finally:
        await db.close()


@pytest.mark.asyncio
async def test_37_mark_email_verified():
    db = await _db()
    try:
        user = await _create_global_user(db)
        await db.flush()
        assert user.email_verified_at is None
        user = await GlobalUserService.mark_email_verified(db, user)
        assert user.email_verified_at is not None
        await db.rollback()
    finally:
        await db.close()
