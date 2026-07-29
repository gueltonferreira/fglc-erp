from __future__ import annotations

import datetime
from uuid import UUID

import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base
from app.models.mixins import TimestampMixin, UUIDPrimaryKeyMixin
from app.models.tenant_management_enums import ProvisioningStatus


class TenantProvisioningJob(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "tenant_provisioning_jobs"
    __table_args__ = (
        sa.UniqueConstraint("idempotency_key", name="uq_tenant_provisioning_jobs_idempotency_key"),
        sa.Index("ix_tenant_provisioning_jobs_tenant_id", "tenant_id"),
        sa.Index("ix_tenant_provisioning_jobs_status", "status", "created_at"),
        sa.CheckConstraint(
            f"status IN ({', '.join(repr(s.value) for s in ProvisioningStatus)})",
            name="ck_tenant_provisioning_jobs_status_valid",
        ),
    )

    tenant_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        sa.ForeignKey("tenants.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    job_type: Mapped[str] = mapped_column(sa.String(64), nullable=False)
    status: Mapped[str] = mapped_column(
        sa.String(20), nullable=False, server_default=ProvisioningStatus.QUEUED.value
    )
    idempotency_key: Mapped[str] = mapped_column(sa.String(255), nullable=False)

    progress: Mapped[int | None] = mapped_column(sa.Integer(), nullable=True)  # 0..100 later
    current_step: Mapped[str | None] = mapped_column(sa.String(80), nullable=True)

    attempts: Mapped[int] = mapped_column(sa.Integer(), nullable=False, server_default=sa.text("0"))
    max_attempts: Mapped[int] = mapped_column(sa.Integer(), nullable=False, server_default=sa.text("8"))

    error_code: Mapped[str | None] = mapped_column(sa.String(64), nullable=True)
    error_message: Mapped[str | None] = mapped_column(sa.Text, nullable=True)  # sanitized by app

    started_at: Mapped[datetime.datetime | None] = mapped_column(sa.DateTime(timezone=True), nullable=True)
    completed_at: Mapped[datetime.datetime | None] = mapped_column(sa.DateTime(timezone=True), nullable=True)
    next_retry_at: Mapped[datetime.datetime | None] = mapped_column(sa.DateTime(timezone=True), nullable=True)

