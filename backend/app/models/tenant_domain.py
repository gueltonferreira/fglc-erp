from __future__ import annotations

import datetime
from typing import Literal
from uuid import UUID

import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.mixins import TimestampMixin, UUIDPrimaryKeyMixin
from app.models.tenant_management_enums import DomainVerificationStatus, SSLStatus


class TenantDomain(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "tenant_domains"
    __table_args__ = (
        sa.UniqueConstraint("host", name="uq_tenant_domains_host"),
        sa.Index("ix_tenant_domains_host", "host"),
        sa.Index("ix_tenant_domains_tenant_primary", "tenant_id", "is_primary"),
        sa.CheckConstraint(
            "kind IN ('subdomain', 'custom')",
            name="ck_tenant_domains_kind",
        ),
        sa.CheckConstraint(
            f"ssl_status IN ({', '.join(repr(s.value) for s in SSLStatus)})",
            name="ck_tenant_domains_ssl_status",
        ),
        sa.CheckConstraint(
            f"verification_status IN ({', '.join(repr(s.value) for s in DomainVerificationStatus)})",
            name="ck_tenant_domains_verification_status",
        ),
        # Only one primary domain per tenant (soft-deletes allowed; we ignore them).
        sa.Index(
            "uq_tenant_domains_primary_per_tenant",
            "tenant_id",
            unique=True,
            postgresql_where=sa.text("is_primary = true AND deleted_at IS NULL"),
        ),
    )

    tenant_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        sa.ForeignKey("tenants.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    host: Mapped[str] = mapped_column(sa.String(255), nullable=False)
    kind: Mapped[Literal["subdomain", "custom"]] = mapped_column(sa.String(20), nullable=False, default="subdomain")

    is_primary: Mapped[bool] = mapped_column(sa.Boolean(), nullable=False, server_default=sa.text("false"))

    verification_status: Mapped[str] = mapped_column(
        sa.String(32),
        nullable=False,
        server_default=DomainVerificationStatus.PENDING.value,
    )
    dns_txt_token: Mapped[str | None] = mapped_column(sa.String(128), nullable=True)
    verified_at: Mapped[datetime.datetime | None] = mapped_column(sa.DateTime(timezone=True), nullable=True)

    ssl_status: Mapped[str] = mapped_column(
        sa.String(20),
        nullable=False,
        server_default=SSLStatus.PENDING.value,
    )
    certificate_expires_at: Mapped[datetime.datetime | None] = mapped_column(sa.DateTime(timezone=True), nullable=True)

    tenant = relationship("Tenant", backref="domains", lazy="selectin")

