"""Legacy identity link — maps FGLC users to GlobalUser (Phase 2.3)."""

from __future__ import annotations

import datetime
from uuid import UUID

import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB, UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base
from app.models.mixins import TimestampMixin, UUIDPrimaryKeyMixin


class LegacyIdentityLink(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "legacy_identity_links"
    __table_args__ = (
        sa.UniqueConstraint("legacy_source", "legacy_user_id", name="uq_legacy_identity_links_source_user"),
        sa.Index("ix_legacy_identity_links_global_user_id", "global_user_id"),
        sa.Index("ix_legacy_identity_links_tenant_id", "tenant_id"),
        sa.CheckConstraint(
            "status IN ('active', 'inactive', 'superseded')",
            name="ck_legacy_identity_links_status_valid",
        ),
    )

    legacy_source: Mapped[str] = mapped_column(sa.String(64), nullable=False)
    legacy_user_id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)

    global_user_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        sa.ForeignKey("global_users.id", ondelete="RESTRICT"),
        nullable=False,
    )
    tenant_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        sa.ForeignKey("tenants.id", ondelete="RESTRICT"),
        nullable=False,
    )

    status: Mapped[str] = mapped_column(sa.String(20), nullable=False, server_default="active")

    linked_at: Mapped[datetime.datetime] = mapped_column(
        sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False
    )
    linked_by: Mapped[UUID | None] = mapped_column(PG_UUID(as_uuid=True), nullable=True)
    verified_at: Mapped[datetime.datetime | None] = mapped_column(sa.DateTime(timezone=True), nullable=True)

    link_metadata: Mapped[dict | None] = mapped_column("metadata", JSONB, nullable=True)
