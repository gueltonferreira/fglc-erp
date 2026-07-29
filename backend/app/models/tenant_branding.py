from __future__ import annotations

from uuid import UUID

import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import UUID as PG_UUID, JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base
from app.models.mixins import TimestampMixin, UUIDPrimaryKeyMixin


class TenantBranding(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "tenant_branding"
    __table_args__ = (
        sa.UniqueConstraint("tenant_id", name="uq_tenant_branding_tenant"),
        sa.Index("ix_tenant_branding_tenant_id", "tenant_id"),
    )

    tenant_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        sa.ForeignKey("tenants.id", ondelete="RESTRICT"),
        nullable=False,
    )

    product_name: Mapped[str | None] = mapped_column(sa.String(120), nullable=True)
    logo_url: Mapped[str | None] = mapped_column(sa.String(500), nullable=True)
    favicon_url: Mapped[str | None] = mapped_column(sa.String(500), nullable=True)
    primary_color: Mapped[str | None] = mapped_column(sa.String(20), nullable=True)
    secondary_color: Mapped[str | None] = mapped_column(sa.String(20), nullable=True)
    accent_color: Mapped[str | None] = mapped_column(sa.String(20), nullable=True)

    support_email: Mapped[str | None] = mapped_column(sa.String(255), nullable=True)
    footer_text: Mapped[str | None] = mapped_column(sa.Text, nullable=True)
    login_background_url: Mapped[str | None] = mapped_column(sa.String(500), nullable=True)

    email_template_config_version: Mapped[int] = mapped_column(sa.Integer(), nullable=False, server_default="1")
    email_template_config: Mapped[dict | None] = mapped_column(JSONB, nullable=True)

