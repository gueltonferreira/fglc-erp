from __future__ import annotations

import uuid
from uuid import UUID

import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base
from app.models.mixins import TimestampMixin, UUIDPrimaryKeyMixin


class TenantRole(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "tenant_roles"
    __table_args__ = (
        sa.UniqueConstraint("tenant_id", "code", name="uq_tenant_roles_tenant_code"),
        sa.Index("ix_tenant_roles_tenant_id", "tenant_id"),
        sa.Index("ix_tenant_roles_active", "is_active", "deleted_at"),
    )

    tenant_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        sa.ForeignKey("tenants.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )

    code: Mapped[str] = mapped_column(sa.String(64), nullable=False)
    name: Mapped[str] = mapped_column(sa.String(120), nullable=False)
    description: Mapped[str | None] = mapped_column(sa.Text, nullable=True)

    is_active: Mapped[bool] = mapped_column(sa.Boolean(), nullable=False, server_default=sa.text("true"))
    is_system: Mapped[bool] = mapped_column(sa.Boolean(), nullable=False, server_default=sa.text("false"))


class TenantPermission(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "tenant_permissions"
    __table_args__ = (
        sa.UniqueConstraint("tenant_id", "namespace", "code", name="uq_tenant_permissions_scope_code"),
        sa.Index("ix_tenant_permissions_tenant_id", "tenant_id"),
        sa.Index("ix_tenant_permissions_active", "is_active", "deleted_at"),
    )

    tenant_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        sa.ForeignKey("tenants.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )

    namespace: Mapped[str] = mapped_column(sa.String(64), nullable=False)
    code: Mapped[str] = mapped_column(sa.String(64), nullable=False)
    name: Mapped[str] = mapped_column(sa.String(120), nullable=False)
    description: Mapped[str | None] = mapped_column(sa.Text, nullable=True)
    is_active: Mapped[bool] = mapped_column(sa.Boolean(), nullable=False, server_default=sa.text("true"))


class TenantRolePermission(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "tenant_role_permissions"
    __table_args__ = (
        sa.UniqueConstraint(
            "tenant_role_id",
            "tenant_permission_id",
            name="uq_tenant_role_permissions_pair",
        ),
        sa.Index("ix_tenant_role_permissions_role", "tenant_role_id"),
        sa.Index("ix_tenant_role_permissions_permission", "tenant_permission_id"),
    )

    tenant_role_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        sa.ForeignKey("tenant_roles.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    tenant_permission_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        sa.ForeignKey("tenant_permissions.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )


class MembershipRole(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "membership_roles"
    __table_args__ = (
        sa.UniqueConstraint("membership_id", "tenant_role_id", name="uq_membership_roles_pair"),
        sa.Index("ix_membership_roles_membership", "membership_id"),
        sa.Index("ix_membership_roles_role", "tenant_role_id"),
    )

    membership_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        sa.ForeignKey("tenant_memberships.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    tenant_role_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        sa.ForeignKey("tenant_roles.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )

    is_active: Mapped[bool] = mapped_column(sa.Boolean(), nullable=False, server_default=sa.text("true"))

