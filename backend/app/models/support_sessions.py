from __future__ import annotations

import datetime
from uuid import UUID

import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base
from app.models.mixins import TimestampMixin, UUIDPrimaryKeyMixin
from app.models.tenant_management_enums import ImpersonationStatus, SupportSessionStatus


class SupportSession(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "support_sessions"
    __table_args__ = (
        sa.Index("ix_support_sessions_operator_tenant", "operator_global_user_id", "tenant_id"),
        sa.CheckConstraint("expires_at >= starts_at", name="ck_support_sessions_expires_after_starts"),
        sa.CheckConstraint(
            f"status IN ({', '.join(repr(s.value) for s in SupportSessionStatus)})",
            name="ck_support_sessions_status_valid",
        ),
    )

    operator_global_user_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        sa.ForeignKey("global_users.id", ondelete="RESTRICT"),
        nullable=False,
    )
    tenant_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        sa.ForeignKey("tenants.id", ondelete="RESTRICT"),
        nullable=False,
    )

    ticket_reference: Mapped[str] = mapped_column(sa.String(160), nullable=False)
    reason: Mapped[str] = mapped_column(sa.Text, nullable=False)

    status: Mapped[str] = mapped_column(
        sa.String(20),
        nullable=False,
        server_default=SupportSessionStatus.ACTIVE.value,
    )
    starts_at: Mapped[datetime.datetime] = mapped_column(sa.DateTime(timezone=True), nullable=False)
    expires_at: Mapped[datetime.datetime] = mapped_column(sa.DateTime(timezone=True), nullable=False)
    ended_at: Mapped[datetime.datetime | None] = mapped_column(sa.DateTime(timezone=True), nullable=True)


class ImpersonationSession(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "impersonation_sessions"
    __table_args__ = (
        sa.Index("ix_impersonation_sessions_operator_tenant", "operator_global_user_id", "tenant_id"),
        sa.CheckConstraint("expires_at >= started_at", name="ck_impersonation_sessions_expires_after_started"),
        sa.CheckConstraint(
            f"status IN ({', '.join(repr(s.value) for s in ImpersonationStatus)})",
            name="ck_impersonation_sessions_status_valid",
        ),
    )

    support_session_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        sa.ForeignKey("support_sessions.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    operator_global_user_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        sa.ForeignKey("global_users.id", ondelete="RESTRICT"),
        nullable=False,
    )
    target_user_id: Mapped[UUID | None] = mapped_column(
        PG_UUID(as_uuid=True),
        nullable=True,
    )
    tenant_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        sa.ForeignKey("tenants.id", ondelete="RESTRICT"),
        nullable=False,
    )

    status: Mapped[str] = mapped_column(
        sa.String(20),
        nullable=False,
        server_default=sa.text("active"),
    )
    started_at: Mapped[datetime.datetime] = mapped_column(sa.DateTime(timezone=True), nullable=False)
    expires_at: Mapped[datetime.datetime] = mapped_column(sa.DateTime(timezone=True), nullable=False)
    ended_at: Mapped[datetime.datetime | None] = mapped_column(sa.DateTime(timezone=True), nullable=True)

    reason: Mapped[str] = mapped_column(sa.Text, nullable=False)

    consent_policy_code: Mapped[str | None] = mapped_column(sa.String(80), nullable=True)

