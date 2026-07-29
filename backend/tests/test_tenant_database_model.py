"""Phase 2.2 — Tenant Management platform database model tests."""

from __future__ import annotations

import asyncio
import datetime
from decimal import Decimal
import uuid

import pytest
from sqlalchemy import select
from sqlalchemy.exc import DBAPIError, IntegrityError, ProgrammingError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.inspection import inspect as sa_inspect

from app.core.database import AsyncSessionLocal, engine
from app.core.schema_sync import alembic_config, verify_orm_schema_sync
from app.models.global_user import GlobalUser
from app.models.tenant import Tenant
from app.models.tenant_domain import TenantDomain
from app.models.tenant_invitation import TenantInvitation
from app.models.tenant_membership import TenantMembership
from app.models.tenant_provisioning import TenantProvisioningJob
from app.models.tenant_rbac import (
    MembershipRole,
    TenantPermission,
    TenantRole,
    TenantRolePermission,
)
from app.models.tenant_migration_status import TenantMigrationStatus
from app.models.tenant_status_history import TenantStatusHistory
from app.models.tenant_usage import TenantUsage
from app.models.subscription_plans import (
    PlanFeature,
    PlanLimit,
    Subscription,
    SubscriptionPlan,
    TenantFeatureOverride,
    TenantLimitOverride,
)
from app.models.support_sessions import ImpersonationSession, SupportSession
from app.models.platform_audit import PlatformAuditLog

from app.modules.tenant_management.seed import ensure_tenant_management_reference_seed


async def _db() -> AsyncSession:
    return AsyncSessionLocal()


async def _ensure(db: AsyncSession) -> None:
    from app.core.schema_sync import ensure_database_ready

    await ensure_database_ready()
    # ensure_database_ready runs alembic to head; no-op for subsequent calls.


def _now_minus(hours: int) -> datetime.datetime:
    return datetime.datetime.now(datetime.UTC) - datetime.timedelta(hours=hours)


@pytest.mark.asyncio
async def test_create_tenant_and_unique_slug():
    from app.core.schema_sync import ensure_database_ready

    await ensure_database_ready()
    async with AsyncSessionLocal() as db:
        slug_a = f"tenant-slug-a-{uuid.uuid4().hex[:8]}"
        slug_b = f"tenant-slug-b-{uuid.uuid4().hex[:8]}"
        t1 = Tenant(slug=slug_a, name="Tenant A", client_pack="generic", is_active=True)
        t2 = Tenant(slug=slug_b, name="Tenant B", client_pack="generic", is_active=True)
        db.add_all([t1, t2])
        await db.commit()

        # Duplicate slug should fail due to uq_tenants_slug.
        db.add(Tenant(slug=slug_a, name="Tenant A2", client_pack="generic", is_active=True))
        with pytest.raises(IntegrityError):
            await db.commit()


@pytest.mark.asyncio
async def test_tenant_domain_unique_and_single_primary():
    from app.core.schema_sync import ensure_database_ready

    await ensure_database_ready()
    async with AsyncSessionLocal() as db:
        tenant_slug = f"tenant-domain-1-{uuid.uuid4().hex[:8]}"
        tenant = Tenant(slug=tenant_slug, name="Tenant Domain 1", client_pack="generic", is_active=True)
        db.add(tenant)
        await db.flush()
        tenant_id = tenant.id

        host1 = f"example-{uuid.uuid4().hex[:8]}.com"
        host2 = f"example-{uuid.uuid4().hex[:8]}.org"
        host3 = f"example-{uuid.uuid4().hex[:8]}.net"
        db.add_all(
            [
                TenantDomain(tenant_id=tenant_id, host=host1, is_primary=True),
                TenantDomain(tenant_id=tenant_id, host=host2, is_primary=False),
            ]
        )
        await db.commit()

        # Duplicate host is globally unique.
        db.add(TenantDomain(tenant_id=tenant_id, host=host1, is_primary=False))
        with pytest.raises(IntegrityError):
            await db.commit()
        await db.rollback()

        # Only one primary per tenant.
        db.add(TenantDomain(tenant_id=tenant_id, host=host3, is_primary=True))
        with pytest.raises(IntegrityError):
            await db.commit()
        await db.rollback()


@pytest.mark.asyncio
async def test_global_user_membership_uniqueness_and_multi_tenant():
    from app.core.schema_sync import ensure_database_ready

    await ensure_database_ready()
    async with AsyncSessionLocal() as db:
        tenant_a = Tenant(
            slug=f"tenant-a-membership-{uuid.uuid4().hex[:8]}",
            name="Tenant A",
            client_pack="generic",
            is_active=True,
        )
        tenant_b = Tenant(
            slug=f"tenant-b-membership-{uuid.uuid4().hex[:8]}",
            name="Tenant B",
            client_pack="generic",
            is_active=True,
        )
        user = GlobalUser(
            email=f"multi-{uuid.uuid4().hex[:10]}@example.com",
            hashed_password="hash",
            full_name="Multi Tenant User",
            status="active",
        )
        db.add_all([tenant_a, tenant_b, user])
        await db.flush()

        m1 = TenantMembership(tenant_id=tenant_a.id, global_user_id=user.id, is_owner=True)
        m2 = TenantMembership(tenant_id=tenant_b.id, global_user_id=user.id, is_owner=False)
        db.add_all([m1, m2])
        await db.commit()

        # Duplicate membership for the same (tenant_id, global_user_id) fails.
        db.add(TenantMembership(tenant_id=tenant_a.id, global_user_id=user.id, is_owner=False))
        with pytest.raises(IntegrityError):
            await db.commit()


@pytest.mark.asyncio
async def test_tenant_rbac_cross_tenant_permission_blocked():
    from app.core.schema_sync import ensure_database_ready

    await ensure_database_ready()
    async with AsyncSessionLocal() as db:
        tenant_a = Tenant(
            slug=f"tenant-rbac-a-{uuid.uuid4().hex[:8]}",
            name="Tenant RBAC A",
            client_pack="generic",
            is_active=True,
        )
        tenant_b = Tenant(
            slug=f"tenant-rbac-b-{uuid.uuid4().hex[:8]}",
            name="Tenant RBAC B",
            client_pack="generic",
            is_active=True,
        )
        user = GlobalUser(
            email=f"rbacuser-{uuid.uuid4().hex[:10]}@example.com",
            hashed_password="hash",
            full_name="RBAC User",
        )
        db.add_all([tenant_a, tenant_b, user])
        await db.flush()

        membership_a = TenantMembership(tenant_id=tenant_a.id, global_user_id=user.id, is_owner=True)
        db.add(membership_a)
        await db.flush()

        role_a = TenantRole(tenant_id=tenant_a.id, code="tenant_admin", name="Tenant Admin", is_system=False)
        perm_a = TenantPermission(
            tenant_id=tenant_a.id, namespace="tenant", code="customers.read", name="Customers read"
        )
        perm_b = TenantPermission(
            tenant_id=tenant_b.id, namespace="tenant", code="customers.read", name="Customers read (B)"
        )
        db.add_all([role_a, perm_a, perm_b])
        await db.flush()

        db.add(TenantRolePermission(tenant_role_id=role_a.id, tenant_permission_id=perm_a.id))
        await db.commit()

        # Cross-tenant assignment should be blocked by trigger.
        db.add(TenantRolePermission(tenant_role_id=role_a.id, tenant_permission_id=perm_b.id))
        with pytest.raises((IntegrityError, ProgrammingError, DBAPIError)):
            await db.commit()
        await db.rollback()


@pytest.mark.asyncio
async def test_subscription_unique_active_trial_per_tenant():
    from app.core.schema_sync import ensure_database_ready

    await ensure_database_ready()
    async with AsyncSessionLocal() as db:
        tenant = Tenant(
            slug=f"tenant-sub-unique-{uuid.uuid4().hex[:8]}",
            name="Tenant Sub Unique",
            client_pack="generic",
            is_active=True,
        )
        plan_code = f"test-plan-{uuid.uuid4().hex[:10]}"
        plan = SubscriptionPlan(
            code=plan_code,
            name="Starter",
            description="Starter seed",
            billing_interval="monthly",
            price={},
            currency="MZN",
            is_public=True,
            status="active",
            trial_days=14,
        )
        db.add_all([tenant, plan])
        await db.flush()

        db.add(Subscription(tenant_id=tenant.id, plan_id=plan.id, status="trial"))
        await db.commit()

        db.add(Subscription(tenant_id=tenant.id, plan_id=plan.id, status="active"))
        with pytest.raises(IntegrityError):
            await db.commit()
        await db.rollback()


@pytest.mark.asyncio
async def test_overrides_usage_and_provisioning_idempotency():
    from app.core.schema_sync import ensure_database_ready

    await ensure_database_ready()
    async with AsyncSessionLocal() as db:
        tenant = Tenant(
            slug=f"tenant-overrides-{uuid.uuid4().hex[:8]}",
            name="Tenant Overrides",
            client_pack="generic",
            is_active=True,
        )
        db.add(tenant)
        await db.flush()
        tenant_id = tenant.id

        db.add(
            TenantFeatureOverride(
                tenant_id=tenant_id,
                feature_key="modules.crm",
                enabled=True,
                source="custom",
                reason="seed",
            )
        )
        db.add(
            TenantLimitOverride(
                tenant_id=tenant_id,
                limit_key="users.max",
                limit_value=Decimal(123),
                unit="users",
                source="custom",
                reason="seed",
            )
        )
        await db.commit()

        # Unique scope (tenant_id, feature_key, source) should block duplicates.
        db.add(
            TenantFeatureOverride(
                tenant_id=tenant_id,
                feature_key="modules.crm",
                enabled=False,
                source="custom",
                reason="duplicate",
            )
        )
        with pytest.raises(IntegrityError):
            await db.commit()
        await db.rollback()

        # TenantUsage uniqueness
        period_start = datetime.datetime.now(datetime.UTC).replace(minute=0, second=0, microsecond=0)
        db.add(
            TenantUsage(
                tenant_id=tenant_id,
                metric_key="users.max",
                period_start=period_start,
                period_end=None,
                quantity=Decimal(1),
                source="seed",
                last_calculated_at=None,
            )
        )
        await db.commit()
        db.add(
            TenantUsage(
                tenant_id=tenant_id,
                metric_key="users.max",
                period_start=period_start,
                period_end=None,
                quantity=Decimal(2),
                source="seed2",
                last_calculated_at=None,
            )
        )
        with pytest.raises(IntegrityError):
            await db.commit()
        await db.rollback()

        # Provisioning job idempotency key uniqueness
        idem_key = f"idem-{uuid.uuid4().hex[:12]}"
        db.add(
            TenantProvisioningJob(
                tenant_id=tenant_id,
                job_type="provisioning",
                status="queued",
                idempotency_key=idem_key,
            )
        )
        await db.commit()
        db.add(
            TenantProvisioningJob(
                tenant_id=tenant_id,
                job_type="provisioning",
                status="queued",
                idempotency_key=idem_key,
            )
        )
        with pytest.raises(IntegrityError):
            await db.commit()
        await db.rollback()


@pytest.mark.asyncio
async def test_support_expired_blocks_and_impersonation_requires_valid_support():
    from app.core.schema_sync import ensure_database_ready

    await ensure_database_ready()
    async with AsyncSessionLocal() as db:
        tenant = Tenant(
            slug=f"tenant-support-{uuid.uuid4().hex[:8]}",
            name="Tenant Support",
            client_pack="generic",
            is_active=True,
        )
        operator = GlobalUser(
            email=f"op-{uuid.uuid4().hex[:10]}@example.com",
            hashed_password="hash",
            full_name="Support Operator",
        )
        db.add_all([tenant, operator])
        await db.flush()
        tenant_id = tenant.id
        operator_id = operator.id
        await db.commit()

        # Expired support session cannot be ACTIVE.
        with pytest.raises((IntegrityError, ProgrammingError, DBAPIError)):
            db.add(
                SupportSession(
                    operator_global_user_id=operator_id,
                    tenant_id=tenant_id,
                    ticket_reference="T-1",
                    reason="expired",
                    status="active",
                    starts_at=_now_minus(2),
                    expires_at=_now_minus(1),
                    ended_at=None,
                )
            )
            await db.commit()
        await db.rollback()

        # Insert a non-active support session then ensure impersonation is blocked.
        support = SupportSession(
            operator_global_user_id=operator_id,
            tenant_id=tenant_id,
            ticket_reference="T-2",
            reason="ended",
            status="ended",
            starts_at=_now_minus(2),
            expires_at=_now_minus(1),
            ended_at=_now_minus(1),
        )
        db.add(support)
        await db.commit()

        await db.refresh(support)
        db.add(
            ImpersonationSession(
                support_session_id=support.id,
                operator_global_user_id=operator_id,
                target_user_id=None,
                tenant_id=tenant_id,
                status="active",
                started_at=_now_minus(1),
                expires_at=_now_minus(0) + datetime.timedelta(hours=1),
                ended_at=None,
                reason="impersonate",
            )
        )
        with pytest.raises((IntegrityError, ProgrammingError, DBAPIError)):
            await db.commit()
        await db.rollback()


@pytest.mark.asyncio
async def test_platform_audit_append_only_trigger_blocks_update():
    from app.core.schema_sync import ensure_database_ready

    await ensure_database_ready()
    async with AsyncSessionLocal() as db:
        tenant = Tenant(
            slug=f"tenant-audit-{uuid.uuid4().hex[:8]}",
            name="Tenant Audit",
            client_pack="generic",
            is_active=True,
        )
        operator = GlobalUser(
            email=f"auditop-{uuid.uuid4().hex[:10]}@example.com",
            hashed_password="hash",
            full_name="Audit Operator",
        )
        db.add_all([tenant, operator])
        await db.flush()
        tenant_id = tenant.id
        operator_id = operator.id

        log = PlatformAuditLog(
            actor_user_id=operator_id,
            actor_type="platform",
            tenant_id=tenant_id,
            action="tenant.create",
            resource_type="tenant",
            resource_id=str(tenant_id),
            request_id="req-1",
            correlation_id="corr-1",
            source_ip="127.0.0.1",
            user_agent="pytest",
            reason="seed",
        )
        db.add(log)
        await db.commit()
        await db.refresh(log)

        log.reason = "updated"
        with pytest.raises((IntegrityError, ProgrammingError, DBAPIError)):
            await db.commit()
        await db.rollback()


@pytest.mark.asyncio
async def test_migrations_upgrade_downgrade_smoke():
    """Downgrade to the pre-2.2 head and re-upgrade to head again."""
    # Important: keep this test last-ish; it mutates the schema.
    cfg = alembic_config()

    async with engine.begin() as conn:
        def _do_migrations(sync_conn):
            cfg.attributes["connection"] = sync_conn
            from alembic import command

            command.downgrade(cfg, "037")

            inspector = sa_inspect(sync_conn)
            assert inspector.has_table("tenants")
            assert not inspector.has_table("tenant_domains")

            command.upgrade(cfg, "head")
            verify_orm_schema_sync(sync_conn)

        await conn.run_sync(_do_migrations)


@pytest.mark.asyncio
async def test_seeds_idempotent_subscription_catalog():
    from app.core.schema_sync import ensure_database_ready

    await ensure_database_ready()
    async with AsyncSessionLocal() as db:
        await ensure_tenant_management_reference_seed(db)
        await db.commit()

        c_plans = await db.execute(select(SubscriptionPlan).where(SubscriptionPlan.deleted_at.is_(None)))
        n_plans_1 = len(c_plans.scalars().all())

        c_feat = await db.execute(select(PlanFeature).where(PlanFeature.deleted_at.is_(None)))
        n_feat_1 = len(c_feat.scalars().all())

        c_lim = await db.execute(select(PlanLimit).where(PlanLimit.deleted_at.is_(None)))
        n_lim_1 = len(c_lim.scalars().all())

        # Run again — should not duplicate.
        await ensure_tenant_management_reference_seed(db)
        await db.commit()

        c_plans2 = await db.execute(select(SubscriptionPlan).where(SubscriptionPlan.deleted_at.is_(None)))
        n_plans_2 = len(c_plans2.scalars().all())

        c_feat2 = await db.execute(select(PlanFeature).where(PlanFeature.deleted_at.is_(None)))
        n_feat_2 = len(c_feat2.scalars().all())

        c_lim2 = await db.execute(select(PlanLimit).where(PlanLimit.deleted_at.is_(None)))
        n_lim_2 = len(c_lim2.scalars().all())

        assert n_plans_1 == n_plans_2
        assert n_feat_1 == n_feat_2
        assert n_lim_1 == n_lim_2

