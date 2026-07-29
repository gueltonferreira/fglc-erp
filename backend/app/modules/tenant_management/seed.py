"""Reference seeds for Tenant Management (Phase 2.2).

Only seeds non-commercial platform catalog data:
- Platform RBAC catalog (idempotent sync using existing implementation)
- Subscription plans: Starter/Professional/Enterprise
- Plan features/limits for those plans

No production runtime behaviour is changed by these seeds; they are safe
to run multiple times.
"""

from __future__ import annotations

from decimal import Decimal
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.rbac_sync import sync_rbac_catalog_async
from app.models.subscription_plans import (
    PlanFeature,
    PlanLimit,
    Subscription,
    SubscriptionPlan,
)


_PLANS = {
    "starter": {
        "name": "Starter",
        "description": "Reference tenant starter plan (seed only).",
        "billing_interval": "monthly",
        "price": {"amount": "0.00", "currency": "MZN"},
        "currency": "MZN",
        "is_public": True,
        "status": "active",
        "trial_days": 14,
        "features": {
            "modules.crm": True,
            "modules.gis": False,
            "modules.approvals": True,
            "modules.api_access": False,
        },
        "limits": {
            "users.max": (Decimal(5), "users"),
            "storage.mb": (Decimal(1024), "mb"),
            "documents.per_month": (Decimal(200), "docs"),
            "workflows.active": (Decimal(50), "workflows"),
            "api.requests_per_day": (Decimal(0), "requests/day"),
            "notifications.email_per_day": (Decimal(50), "emails/day"),
            "integrations.max": (Decimal(0), "integrations"),
        },
    },
    "professional": {
        "name": "Professional",
        "description": "Reference tenant professional plan (seed only).",
        "billing_interval": "monthly",
        "price": {"amount": "0.00", "currency": "MZN"},
        "currency": "MZN",
        "is_public": True,
        "status": "active",
        "trial_days": 14,
        "features": {
            "modules.crm": True,
            "modules.gis": True,
            "modules.approvals": True,
            "modules.api_access": True,
        },
        "limits": {
            "users.max": (Decimal(25), "users"),
            "storage.mb": (Decimal(10240), "mb"),
            "documents.per_month": (Decimal(2000), "docs"),
            "workflows.active": (Decimal(500), "workflows"),
            "api.requests_per_day": (Decimal(10000), "requests/day"),
            "notifications.email_per_day": (Decimal(500), "emails/day"),
            "integrations.max": (Decimal(3), "integrations"),
        },
    },
    "enterprise": {
        "name": "Enterprise",
        "description": "Reference tenant enterprise plan (seed only).",
        "billing_interval": "monthly",
        "price": {"amount": "0.00", "currency": "MZN"},
        "currency": "MZN",
        "is_public": True,
        "status": "active",
        "trial_days": 14,
        "features": {
            "modules.crm": True,
            "modules.gis": True,
            "modules.approvals": True,
            "modules.api_access": True,
        },
        "limits": {
            # -1 = unlimited (architecture contract; billing values pending business decision)
            "users.max": (Decimal(-1), "users"),
            "storage.mb": (Decimal(102400), "mb"),
            "documents.per_month": (Decimal(-1), "docs"),
            "workflows.active": (Decimal(-1), "workflows"),
            "api.requests_per_day": (Decimal(100000), "requests/day"),
            "notifications.email_per_day": (Decimal(5000), "emails/day"),
            "integrations.max": (Decimal(-1), "integrations"),
        },
    },
}


async def ensure_tenant_management_reference_seed(db: AsyncSession) -> dict[str, object]:
    """Idempotently seeds RBAC catalog + subscription plans/features/limits."""
    await sync_rbac_catalog_async(db)

    seeded_plans: list[str] = []
    for code, payload in _PLANS.items():
        plan = await _get_plan_by_code(db, code)
        if plan is None:
            plan = SubscriptionPlan(
                code=code,
                name=payload["name"],
                description=payload["description"],
                billing_interval=payload["billing_interval"],
                price=payload["price"],
                currency=payload["currency"],
                is_public=payload["is_public"],
                status=payload["status"],
                trial_days=payload["trial_days"],
            )
            db.add(plan)
            await db.flush()
        else:
            # Keep idempotent: update only the catalog fields we seed.
            plan.name = payload["name"]
            plan.description = payload["description"]
            plan.billing_interval = payload["billing_interval"]
            plan.price = payload["price"]
            plan.currency = payload["currency"]
            plan.is_public = payload["is_public"]
            plan.status = payload["status"]
            plan.trial_days = payload["trial_days"]

        await _seed_plan_features(db, plan.id, payload["features"])
        await _seed_plan_limits(db, plan.id, payload["limits"])
        seeded_plans.append(code)

    # No tenant data seeded here.
    return {"seeded_plans": seeded_plans}


async def _get_plan_by_code(db: AsyncSession, code: str) -> SubscriptionPlan | None:
    res = await db.execute(
        select(SubscriptionPlan).where(SubscriptionPlan.code == code, SubscriptionPlan.deleted_at.is_(None))
    )
    return res.scalar_one_or_none()


async def _seed_plan_features(db: AsyncSession, plan_id: UUID, features: dict[str, bool]) -> None:
    existing_rows = await db.execute(
        select(PlanFeature).where(PlanFeature.plan_id == plan_id, PlanFeature.deleted_at.is_(None))
    )
    existing = {row.feature_key: row for row in existing_rows.scalars().all()}

    for feature_key, enabled in features.items():
        row = existing.get(feature_key)
        if row is None:
            db.add(
                PlanFeature(
                    plan_id=plan_id,
                    feature_key=feature_key,
                    enabled=enabled,
                    configuration=None,
                )
            )
        else:
            row.enabled = enabled


async def _seed_plan_limits(
    db: AsyncSession,
    plan_id: UUID,
    limits: dict[str, tuple[Decimal, str]],
) -> None:
    existing_rows = await db.execute(
        select(PlanLimit).where(PlanLimit.plan_id == plan_id, PlanLimit.deleted_at.is_(None))
    )
    existing = {row.limit_key: row for row in existing_rows.scalars().all()}

    for limit_key, (limit_value, unit) in limits.items():
        row = existing.get(limit_key)
        if row is None:
            db.add(
                PlanLimit(
                    plan_id=plan_id,
                    limit_key=limit_key,
                    limit_value=limit_value,
                    unit=unit,
                    hard_limit=True,
                )
            )
        else:
            row.limit_value = limit_value
            row.unit = unit

