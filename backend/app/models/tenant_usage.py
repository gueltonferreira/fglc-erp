from __future__ import annotations

import datetime
from decimal import Decimal
from uuid import UUID

import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base
from app.models.mixins import TimestampMixin, UUIDPrimaryKeyMixin


class TenantUsage(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "tenant_usage"
    __table_args__ = (
        sa.UniqueConstraint("tenant_id", "metric_key", "period_start", name="uq_tenant_usage_scope_period"),
        sa.Index("ix_tenant_usage_tenant_period_start", "tenant_id", "period_start"),
        sa.CheckConstraint("quantity >= 0", name="ck_tenant_usage_quantity_non_negative"),
    )

    tenant_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        sa.ForeignKey("tenants.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    metric_key: Mapped[str] = mapped_column(sa.String(120), nullable=False)
    period_start: Mapped[datetime.datetime] = mapped_column(sa.DateTime(timezone=True), nullable=False)
    period_end: Mapped[datetime.datetime | None] = mapped_column(sa.DateTime(timezone=True), nullable=True)

    quantity: Mapped[Decimal] = mapped_column(sa.Numeric(24, 6), nullable=False)
    source: Mapped[str | None] = mapped_column(sa.String(64), nullable=True)

    last_calculated_at: Mapped[datetime.datetime | None] = mapped_column(sa.DateTime(timezone=True), nullable=True)

