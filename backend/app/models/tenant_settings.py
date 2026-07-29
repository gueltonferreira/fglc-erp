from __future__ import annotations

from uuid import UUID

import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB, UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base
from app.models.mixins import TimestampMixin, UUIDPrimaryKeyMixin


class TenantSettings(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "tenant_settings"
    __table_args__ = (
        sa.UniqueConstraint("tenant_id", name="uq_tenant_settings_tenant"),
        sa.Index("ix_tenant_settings_tenant_id", "tenant_id"),
    )

    tenant_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        sa.ForeignKey("tenants.id", ondelete="RESTRICT"),
        nullable=False,
    )

    # JSONB configuration blobs. Versioned to allow safe schema evolution.
    modules_enabled: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    tax_configuration: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    numbering_configuration: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    datetime_formats: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    currency_formatting: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    document_prefixes: Mapped[dict | None] = mapped_column(JSONB, nullable=True)

    default_language: Mapped[str | None] = mapped_column(sa.String(24), nullable=True)
    timezone: Mapped[str | None] = mapped_column(sa.String(64), nullable=True)

    business_rules_version: Mapped[int] = mapped_column(sa.Integer(), nullable=False, server_default="1")
    business_rules: Mapped[dict | None] = mapped_column(JSONB, nullable=True)

    data_retention: Mapped[dict | None] = mapped_column(JSONB, nullable=True)

