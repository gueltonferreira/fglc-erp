from __future__ import annotations

import datetime
from uuid import UUID

import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB, UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base
from app.models.mixins import UUIDPrimaryKeyMixin
from app.models.tenant_management_enums import TenantStatus


class TenantStatusHistory(Base, UUIDPrimaryKeyMixin):
    """Append-only record of tenant status transitions."""

    __tablename__ = "tenant_status_history"
    __table_args__ = (
        sa.Index("ix_tenant_status_history_tenant_id", "tenant_id"),
        sa.CheckConstraint(
            f"from_status IN ({', '.join(repr(s.value) for s in TenantStatus)})",
            name="ck_tenant_status_history_from_status_valid",
        ),
        sa.CheckConstraint(
            f"to_status IN ({', '.join(repr(s.value) for s in TenantStatus)})",
            name="ck_tenant_status_history_to_status_valid",
        ),
    )

    tenant_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        sa.ForeignKey("tenants.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    from_status: Mapped[str] = mapped_column(sa.String(32), nullable=False)
    to_status: Mapped[str] = mapped_column(sa.String(32), nullable=False)
    reason: Mapped[str | None] = mapped_column(sa.Text, nullable=True)
    actor_global_user_id: Mapped[UUID | None] = mapped_column(
        PG_UUID(as_uuid=True),
        nullable=True,
    )
    actor_role: Mapped[str | None] = mapped_column(sa.String(64), nullable=True)
    status_history_metadata: Mapped[dict | None] = mapped_column("metadata", JSONB, nullable=True)

    occurred_at: Mapped[datetime.datetime] = mapped_column(
        sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False
    )

