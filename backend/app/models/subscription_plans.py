from __future__ import annotations

import datetime
from decimal import Decimal
from uuid import UUID

import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB, UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base
from app.models.mixins import TimestampMixin, UUIDPrimaryKeyMixin
from app.models.tenant_management_enums import SubscriptionStatus


class SubscriptionPlan(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "subscription_plans"
    __table_args__ = (
        sa.UniqueConstraint("code", name="uq_subscription_plans_code"),
        sa.Index("ix_subscription_plans_status", "is_public", "deleted_at"),
    )

    code: Mapped[str] = mapped_column(sa.String(50), nullable=False, index=True)
    name: Mapped[str] = mapped_column(sa.String(160), nullable=False)
    description: Mapped[str | None] = mapped_column(sa.Text, nullable=True)
    billing_interval: Mapped[str] = mapped_column(sa.String(32), nullable=False, server_default="monthly")
    price: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    currency: Mapped[str] = mapped_column(sa.String(3), nullable=False, server_default="MZN")
    is_public: Mapped[bool] = mapped_column(sa.Boolean(), nullable=False, server_default=sa.text("false"))
    status: Mapped[str] = mapped_column(sa.String(32), nullable=False, server_default=sa.text("'active'"))
    trial_days: Mapped[int] = mapped_column(sa.Integer(), nullable=False, server_default=sa.text("0"))


class PlanFeature(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "plan_features"
    __table_args__ = (
        sa.UniqueConstraint("plan_id", "feature_key", name="uq_plan_features_plan_feature_key"),
        sa.Index("ix_plan_features_plan_id", "plan_id"),
    )

    plan_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        sa.ForeignKey("subscription_plans.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    feature_key: Mapped[str] = mapped_column(sa.String(120), nullable=False)
    enabled: Mapped[bool] = mapped_column(sa.Boolean(), nullable=False, server_default=sa.text("true"))
    configuration: Mapped[dict | None] = mapped_column(JSONB, nullable=True)


class PlanLimit(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "plan_limits"
    __table_args__ = (
        sa.UniqueConstraint("plan_id", "limit_key", name="uq_plan_limits_plan_limit_key"),
        sa.Index("ix_plan_limits_plan_id", "plan_id"),
    )

    plan_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        sa.ForeignKey("subscription_plans.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    limit_key: Mapped[str] = mapped_column(sa.String(120), nullable=False)
    limit_value: Mapped[Decimal | None] = mapped_column(sa.Numeric(24, 6), nullable=True)
    unit: Mapped[str | None] = mapped_column(sa.String(32), nullable=True)
    hard_limit: Mapped[bool] = mapped_column(sa.Boolean(), nullable=False, server_default=sa.text("true"))


class Subscription(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "subscriptions"
    __table_args__ = (
        sa.Index("ix_subscriptions_tenant_id", "tenant_id"),
        # Only one active subscription per tenant (trial+active are mutually exclusive).
        sa.Index(
            "uq_subscriptions_one_active_per_tenant",
            "tenant_id",
            unique=True,
            postgresql_where=sa.text("status IN ('trial','active') AND deleted_at IS NULL"),
        ),
    )

    tenant_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        sa.ForeignKey("tenants.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    plan_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        sa.ForeignKey("subscription_plans.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    status: Mapped[str] = mapped_column(sa.String(32), nullable=False, server_default=SubscriptionStatus.TRIAL.value)

    started_at: Mapped[datetime.datetime | None] = mapped_column(sa.DateTime(timezone=True), nullable=True)
    trial_ends_at: Mapped[datetime.datetime | None] = mapped_column(sa.DateTime(timezone=True), nullable=True)

    current_period_start: Mapped[datetime.datetime | None] = mapped_column(sa.DateTime(timezone=True), nullable=True)
    current_period_end: Mapped[datetime.datetime | None] = mapped_column(sa.DateTime(timezone=True), nullable=True)

    cancel_at_period_end: Mapped[bool] = mapped_column(sa.Boolean(), nullable=False, server_default=sa.text("false"))
    cancelled_at: Mapped[datetime.datetime | None] = mapped_column(sa.DateTime(timezone=True), nullable=True)
    suspended_at: Mapped[datetime.datetime | None] = mapped_column(sa.DateTime(timezone=True), nullable=True)

    external_reference: Mapped[str | None] = mapped_column(sa.String(128), nullable=True)


class TenantFeatureOverride(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "tenant_feature_overrides"
    __table_args__ = (
        sa.Index("ix_tenant_feature_overrides_tenant_id", "tenant_id"),
        sa.UniqueConstraint("tenant_id", "feature_key", "source", name="uq_tenant_feature_overrides_scope_source"),
    )

    tenant_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        sa.ForeignKey("tenants.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    feature_key: Mapped[str] = mapped_column(sa.String(120), nullable=False)
    enabled: Mapped[bool] = mapped_column(sa.Boolean(), nullable=False)
    source: Mapped[str] = mapped_column(sa.String(32), nullable=False, server_default=sa.text("'custom'"))
    expires_at: Mapped[datetime.datetime | None] = mapped_column(sa.DateTime(timezone=True), nullable=True)
    reason: Mapped[str | None] = mapped_column(sa.Text, nullable=True)
    authorized_by_global_user_id: Mapped[UUID | None] = mapped_column(PG_UUID(as_uuid=True), nullable=True)


class TenantLimitOverride(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "tenant_limit_overrides"
    __table_args__ = (
        sa.Index("ix_tenant_limit_overrides_tenant_id", "tenant_id"),
        sa.UniqueConstraint("tenant_id", "limit_key", "source", name="uq_tenant_limit_overrides_scope_source"),
    )

    tenant_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        sa.ForeignKey("tenants.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    limit_key: Mapped[str] = mapped_column(sa.String(120), nullable=False)
    limit_value: Mapped[Decimal | None] = mapped_column(sa.Numeric(24, 6), nullable=True)
    unit: Mapped[str | None] = mapped_column(sa.String(32), nullable=True)
    source: Mapped[str] = mapped_column(sa.String(32), nullable=False, server_default=sa.text("'custom'"))
    expires_at: Mapped[datetime.datetime | None] = mapped_column(sa.DateTime(timezone=True), nullable=True)
    reason: Mapped[str | None] = mapped_column(sa.Text, nullable=True)
    authorized_by_global_user_id: Mapped[UUID | None] = mapped_column(PG_UUID(as_uuid=True), nullable=True)

