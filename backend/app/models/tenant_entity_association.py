"""Tenant entity association — preparation mechanism (Phase 2.4).

Stores planned/verified associations between legacy FGLC entity IDs and a
tenant without migrating or rewriting commercial rows. No backfill in this phase.
"""

from __future__ import annotations

import datetime
from uuid import UUID

import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB, UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base
from app.models.mixins import TimestampMixin, UUIDPrimaryKeyMixin


class TenantEntityAssociation(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "tenant_entity_associations"
    __table_args__ = (
        sa.UniqueConstraint(
            "legacy_source",
            "entity_type",
            "entity_id",
            name="uq_tenant_entity_associations_source_type_id",
        ),
        sa.Index("ix_tenant_entity_associations_tenant_id", "tenant_id"),
        sa.Index("ix_tenant_entity_associations_entity_type", "entity_type"),
        sa.CheckConstraint(
            "status IN ('planned', 'verified', 'superseded')",
            name="ck_tenant_entity_associations_status_valid",
        ),
    )

    legacy_source: Mapped[str] = mapped_column(sa.String(64), nullable=False, server_default="fglc")
    entity_type: Mapped[str] = mapped_column(sa.String(64), nullable=False)
    entity_id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)

    tenant_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        sa.ForeignKey("tenants.id", ondelete="RESTRICT"),
        nullable=False,
    )

    status: Mapped[str] = mapped_column(sa.String(20), nullable=False, server_default="planned")
    association_method: Mapped[str | None] = mapped_column(sa.String(64), nullable=True)

    planned_at: Mapped[datetime.datetime] = mapped_column(
        sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False
    )
    verified_at: Mapped[datetime.datetime | None] = mapped_column(sa.DateTime(timezone=True), nullable=True)
    planned_by: Mapped[UUID | None] = mapped_column(PG_UUID(as_uuid=True), nullable=True)

    association_metadata: Mapped[dict | None] = mapped_column("metadata", JSONB, nullable=True)
