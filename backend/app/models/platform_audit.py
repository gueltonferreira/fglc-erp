from __future__ import annotations

import datetime
from uuid import UUID

import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB, UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base
from app.models.mixins import UUIDPrimaryKeyMixin, TimestampMixin
from app.models.tenant_management_enums import AuditActorType, SecuritySeverity


class PlatformAuditLog(Base, UUIDPrimaryKeyMixin):
    """Append-only audit log for platform/tenant management actions."""

    __tablename__ = "platform_audit_logs"
    __table_args__ = (
        sa.Index("ix_platform_audit_logs_tenant_id", "tenant_id"),
        sa.Index("ix_platform_audit_logs_request_id", "request_id"),
        sa.CheckConstraint(
            f"actor_type IN ({', '.join(repr(s.value) for s in AuditActorType)})",
            name="ck_platform_audit_logs_actor_type_valid",
        ),
    )

    occurred_at: Mapped[datetime.datetime] = mapped_column(
        sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")
    )

    actor_user_id: Mapped[UUID | None] = mapped_column(PG_UUID(as_uuid=True), nullable=True)
    actor_type: Mapped[str] = mapped_column(sa.String(40), nullable=False)

    tenant_id: Mapped[UUID | None] = mapped_column(
        PG_UUID(as_uuid=True),
        sa.ForeignKey("tenants.id", ondelete="RESTRICT"),
        nullable=True,
    )

    action: Mapped[str] = mapped_column(sa.String(120), nullable=False)
    resource_type: Mapped[str] = mapped_column(sa.String(80), nullable=False)
    resource_id: Mapped[str | None] = mapped_column(sa.String(200), nullable=True)

    request_id: Mapped[str | None] = mapped_column(sa.String(128), nullable=True)
    correlation_id: Mapped[str | None] = mapped_column(sa.String(128), nullable=True)

    source_ip: Mapped[str | None] = mapped_column(sa.String(45), nullable=True)
    user_agent: Mapped[str | None] = mapped_column(sa.Text, nullable=True)

    reason: Mapped[str | None] = mapped_column(sa.Text, nullable=True)
    before_data: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    after_data: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    audit_metadata: Mapped[dict | None] = mapped_column("metadata", JSONB, nullable=True)

    support_session_id: Mapped[UUID | None] = mapped_column(
        PG_UUID(as_uuid=True),
        sa.ForeignKey("support_sessions.id", ondelete="RESTRICT"),
        nullable=True,
    )
    impersonation_session_id: Mapped[UUID | None] = mapped_column(
        PG_UUID(as_uuid=True),
        sa.ForeignKey("impersonation_sessions.id", ondelete="RESTRICT"),
        nullable=True,
    )


class SecurityEvent(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "security_events"
    __table_args__ = (
        sa.Index("ix_security_events_tenant_id", "tenant_id"),
        sa.Index("ix_security_events_request_id", "request_id"),
        sa.CheckConstraint(
            f"severity IN ({', '.join(repr(s.value) for s in SecuritySeverity)})",
            name="ck_security_events_severity_valid",
        ),
    )

    severity: Mapped[str] = mapped_column(sa.String(20), nullable=False)
    category: Mapped[str] = mapped_column(sa.String(80), nullable=False)
    event_type: Mapped[str] = mapped_column(sa.String(120), nullable=False)

    tenant_id: Mapped[UUID | None] = mapped_column(
        PG_UUID(as_uuid=True),
        sa.ForeignKey("tenants.id", ondelete="RESTRICT"),
        nullable=True,
    )
    user_id: Mapped[UUID | None] = mapped_column(PG_UUID(as_uuid=True), nullable=True)

    request_id: Mapped[str | None] = mapped_column(sa.String(128), nullable=True)
    detected_at: Mapped[datetime.datetime] = mapped_column(
        sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")
    )
    resolved_at: Mapped[datetime.datetime | None] = mapped_column(sa.DateTime(timezone=True), nullable=True)

    metadata_sanitized: Mapped[dict | None] = mapped_column(JSONB, nullable=True)

