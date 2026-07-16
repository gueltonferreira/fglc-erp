"""Zentra multi-tenant identity model.

Every independent company is a Tenant. Client packs (e.g. ``fglc``) supply
branding/plugins; the tenant row is the runtime isolation key for all data.
"""

from __future__ import annotations

import uuid

from sqlalchemy import Boolean, Index, String, Text, UniqueConstraint
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base
from app.models.mixins import TimestampMixin, UUIDPrimaryKeyMixin

# Deterministic ID for the bootstrap FGLC tenant (migration + seeds).
FGLC_TENANT_ID = uuid.UUID('a0000000-0000-4000-8000-0000000000f1')
FGLC_TENANT_SLUG = 'fglc'


class Tenant(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Independent company / workspace on the Zentra Platform."""

    __tablename__ = 'tenants'
    __table_args__ = (
        UniqueConstraint('slug', name='uq_tenants_slug'),
        Index('ix_tenants_client_pack', 'client_pack'),
        Index('ix_tenants_active_not_deleted', 'is_active', 'deleted_at'),
    )

    slug: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    # Which client configuration pack powers this tenant (plugins/branding).
    client_pack: Mapped[str] = mapped_column(String(64), nullable=False, default='generic')
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    # Free-form tenant feature flags / limits (plans, modules enabled).
    config: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
