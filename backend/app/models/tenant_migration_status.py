from __future__ import annotations

import datetime
from uuid import UUID

import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base
from app.models.mixins import TimestampMixin, UUIDPrimaryKeyMixin
from app.models.tenant_management_enums import MigrationStatus


class TenantMigrationStatus(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "tenant_migration_statuses"
    __table_args__ = (
        sa.UniqueConstraint("tenant_id", "migration_name", name="uq_tenant_migration_status_scope"),
        sa.Index("ix_tenant_migration_status_status", "status", "created_at"),
        sa.CheckConstraint(
            f"status IN ({', '.join(repr(s.value) for s in MigrationStatus)})",
            name="ck_tenant_migration_status_valid",
        ),
    )

    tenant_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        sa.ForeignKey("tenants.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    migration_name: Mapped[str] = mapped_column(sa.String(200), nullable=False)
    version: Mapped[str | None] = mapped_column(sa.String(64), nullable=True)

    status: Mapped[str] = mapped_column(
        sa.String(20),
        nullable=False,
        server_default=MigrationStatus.QUEUED.value,
    )

    started_at: Mapped[datetime.datetime | None] = mapped_column(sa.DateTime(timezone=True), nullable=True)
    completed_at: Mapped[datetime.datetime | None] = mapped_column(sa.DateTime(timezone=True), nullable=True)

    checksum: Mapped[str | None] = mapped_column(sa.String(128), nullable=True)
    error_message: Mapped[str | None] = mapped_column(sa.Text, nullable=True)  # sanitized by app

