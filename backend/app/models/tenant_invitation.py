from __future__ import annotations

import datetime
from uuid import UUID

import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB, UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base
from app.models.mixins import TimestampMixin, UUIDPrimaryKeyMixin


class TenantInvitation(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "tenant_invitations"
    __table_args__ = (
        sa.Index("ix_tenant_invitations_tenant_id", "tenant_id"),
        sa.Index("ix_tenant_invitations_expires_at", "expires_at"),
        sa.UniqueConstraint("token_hash", name="uq_tenant_invitations_token_hash"),
        sa.CheckConstraint(
            "status IN ('pending', 'accepted', 'expired', 'revoked')",
            name="ck_tenant_invitations_status_valid",
        ),
    )

    tenant_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        sa.ForeignKey("tenants.id", ondelete="RESTRICT"),
        nullable=False,
    )
    email: Mapped[str] = mapped_column(sa.String(255), nullable=False, index=True)

    # Optional set of role codes the invitation grants by default.
    role_codes: Mapped[list[str] | None] = mapped_column(JSONB, nullable=True)

    token_hash: Mapped[str] = mapped_column(sa.String(255), nullable=False)
    expires_at: Mapped[datetime.datetime] = mapped_column(sa.DateTime(timezone=True), nullable=False)
    accepted_at: Mapped[datetime.datetime | None] = mapped_column(sa.DateTime(timezone=True), nullable=True)

    invited_by_global_user_id: Mapped[UUID | None] = mapped_column(
        PG_UUID(as_uuid=True),
        nullable=True,
    )

    status: Mapped[str] = mapped_column(sa.String(20), nullable=False, server_default=sa.text("'pending'"))

