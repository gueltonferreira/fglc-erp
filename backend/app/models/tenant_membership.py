from __future__ import annotations

import datetime
from uuid import UUID

import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB, UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base
from app.models.mixins import TimestampMixin, UUIDPrimaryKeyMixin
from app.models.tenant_management_enums import MembershipStatus


class TenantMembership(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "tenant_memberships"
    __table_args__ = (
        sa.UniqueConstraint("tenant_id", "global_user_id", name="uq_tenant_memberships_tenant_user"),
        sa.Index("ix_tenant_memberships_tenant_id", "tenant_id"),
        sa.CheckConstraint(
            f"status IN ({', '.join(repr(s.value) for s in MembershipStatus)})",
            name="ck_tenant_memberships_status_valid",
        ),
        # Only one active owner per tenant.
        sa.Index(
            "uq_tenant_memberships_primary_owner_per_tenant",
            "tenant_id",
            unique=True,
            postgresql_where=sa.text("is_owner = true AND status = 'active' AND deleted_at IS NULL"),
        ),
    )

    tenant_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        sa.ForeignKey("tenants.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    global_user_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        sa.ForeignKey("global_users.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )

    status: Mapped[str] = mapped_column(
        sa.String(20),
        nullable=False,
        server_default=MembershipStatus.ACTIVE.value,
    )
    is_owner: Mapped[bool] = mapped_column(sa.Boolean(), nullable=False, server_default=sa.text("false"))

    # Role code within the tenant (Phase later will materialize it in membership_roles).
    default_role_code: Mapped[str | None] = mapped_column(sa.String(64), nullable=True)

    joined_at: Mapped[datetime.datetime | None] = mapped_column(sa.DateTime(timezone=True), nullable=True)
    invited_at: Mapped[datetime.datetime | None] = mapped_column(sa.DateTime(timezone=True), nullable=True)
    suspended_at: Mapped[datetime.datetime | None] = mapped_column(sa.DateTime(timezone=True), nullable=True)
    terminated_at: Mapped[datetime.datetime | None] = mapped_column(sa.DateTime(timezone=True), nullable=True)

    membership_metadata: Mapped[dict | None] = mapped_column("metadata", JSONB, nullable=True)

