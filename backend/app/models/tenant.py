"""Zentra multi-tenant identity model.

Every independent company is a Tenant. Client packs (e.g. ``fglc``) supply
branding/plugins; the tenant row is the runtime isolation key for all data.
"""

from __future__ import annotations

import uuid

from sqlalchemy import Boolean, CheckConstraint, DateTime, Index, Integer, String, Text, UniqueConstraint
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base
from app.models.mixins import TimestampMixin, UUIDPrimaryKeyMixin
from app.models.tenant_management_enums import TenantStatus

# Deterministic ID for the bootstrap FGLC tenant (migration + seeds).
FGLC_TENANT_ID = uuid.UUID('a0000000-0000-4000-8000-0000000000f1')
FGLC_TENANT_SLUG = 'fglc'


class Tenant(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Independent company / workspace on the Zentra Platform."""

    __tablename__ = 'tenants'
    __table_args__ = (
        UniqueConstraint('slug', name='uq_tenants_slug'),
        UniqueConstraint('public_id', name='uq_tenants_public_id'),
        Index('ix_tenants_client_pack', 'client_pack'),
        Index('ix_tenants_active_not_deleted', 'is_active', 'deleted_at'),
        CheckConstraint(
            f"status IN ({', '.join(repr(s.value) for s in TenantStatus)})",
            name='ck_tenants_status_valid',
        ),
        CheckConstraint(
            "status <> 'TERMINATED' OR terminated_at IS NOT NULL",
            name='ck_tenants_terminated_requires_terminated_at',
        ),
        CheckConstraint(
            "status <> 'SUSPENDED' OR suspended_at IS NOT NULL",
            name='ck_tenants_suspended_requires_suspended_at',
        ),
    )

    slug: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    # Tenant legal name (for billing/legal documents).
    legal_name: Mapped[str] = mapped_column(String(200), nullable=False, server_default='FGLC Grupo')
    # Which client configuration pack powers this tenant (plugins/branding).
    client_pack: Mapped[str] = mapped_column(String(64), nullable=False, default='generic')
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    # Free-form tenant feature flags / limits (plans, modules enabled).
    config: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)

    # ── Tenant Management fields (Phase 2.2) ────────────────────────────────
    public_id: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        default=lambda: uuid.uuid4().hex[:32],
        index=True,
    )
    status: Mapped[str] = mapped_column(String(32), nullable=False, server_default=TenantStatus.ACTIVE.value)

    country_code: Mapped[str] = mapped_column(String(4), nullable=False, server_default='MZ')
    timezone: Mapped[str] = mapped_column(String(64), nullable=False, server_default='UTC')
    locale: Mapped[str] = mapped_column(String(16), nullable=False, server_default='pt')
    currency: Mapped[str] = mapped_column(String(3), nullable=False, server_default='MZN')

    # Optional link to subscription catalog (FK added in later phase if needed).
    plan_id: Mapped[UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)

    activated_at: Mapped[DateTime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    suspended_at: Mapped[DateTime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    terminated_at: Mapped[DateTime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    # Free-form metadata for internal operational flags.
    tenant_metadata: Mapped[dict | None] = mapped_column("metadata", JSONB, nullable=True)

    # Optimistic lock counter.
    version: Mapped[int] = mapped_column(Integer, nullable=False, server_default='0')

    @property
    def display_name(self) -> str:
        """Blueprint alias: `display_name` maps to existing `tenants.name`."""
        return self.name
