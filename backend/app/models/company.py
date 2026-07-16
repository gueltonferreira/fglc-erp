"""Company Configuration — singleton company settings."""

from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import Boolean, DateTime, ForeignKey, Index, Integer, String, Text, UniqueConstraint
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base
from app.models.mixins import TimestampMixin, UUIDPrimaryKeyMixin
from app.models.tenant import FGLC_TENANT_ID


class CompanySettings(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Singleton row for tenant company configuration.

    Sensitive values in JSONB (smtp_password, api keys) are write-only:
    responses mask them; omit field or send empty string to keep previous.
    """

    __tablename__ = 'company_settings'
    __table_args__ = (
        UniqueConstraint('tenant_id', name='uq_company_settings_tenant'),
        Index('ix_company_settings_deleted_at', 'deleted_at'),
        Index('ix_company_settings_tenant_id', 'tenant_id'),
    )

    # Legacy singleton key retained for compatibility; uniqueness is per-tenant.
    singleton_key: Mapped[str] = mapped_column(String(40), nullable=False, default='default')
    tenant_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey('tenants.id', ondelete='RESTRICT'),
        nullable=False,
        default=FGLC_TENANT_ID,
        index=True,
    )

    # ── Company information ───────────────────────────────────────────────
    legal_name: Mapped[str] = mapped_column(String(200), nullable=False, default='FGLC Grupo')
    trade_name: Mapped[str] = mapped_column(String(200), nullable=False, default='FGLC ERP')
    nuit: Mapped[str | None] = mapped_column(String(20), nullable=True)
    commercial_registry: Mapped[str | None] = mapped_column(String(80), nullable=True)
    industry: Mapped[str | None] = mapped_column(String(120), nullable=True)
    founded_year: Mapped[int | None] = mapped_column(Integer, nullable=True)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)

    # ── Branding ──────────────────────────────────────────────────────────
    logo_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    favicon_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    primary_color: Mapped[str] = mapped_column(String(20), nullable=False, default='#1B4D3E')
    secondary_color: Mapped[str] = mapped_column(String(20), nullable=False, default='#C4A35A')
    accent_color: Mapped[str | None] = mapped_column(String(20), nullable=True)

    # ── Address ───────────────────────────────────────────────────────────
    address_line1: Mapped[str | None] = mapped_column(String(255), nullable=True)
    address_line2: Mapped[str | None] = mapped_column(String(255), nullable=True)
    city: Mapped[str | None] = mapped_column(String(120), nullable=True)
    province: Mapped[str | None] = mapped_column(String(120), nullable=True)
    postal_code: Mapped[str | None] = mapped_column(String(30), nullable=True)
    country: Mapped[str] = mapped_column(String(120), nullable=False, default='MZ')

    # ── Contacts ──────────────────────────────────────────────────────────
    phone: Mapped[str | None] = mapped_column(String(40), nullable=True)
    mobile: Mapped[str | None] = mapped_column(String(40), nullable=True)
    email: Mapped[str | None] = mapped_column(String(255), nullable=True)
    support_email: Mapped[str | None] = mapped_column(String(255), nullable=True)
    website: Mapped[str | None] = mapped_column(String(255), nullable=True)

    # ── JSONB sections ────────────────────────────────────────────────────
    # [{bank_name, account_name, account_number, iban, swift, currency, is_default}]
    banking: Mapped[dict | list | None] = mapped_column(JSONB, nullable=True)
    # {currency, late_penalty_rate, max_installment_months, min_installment_months, ...}
    financial_defaults: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    # {client, contract, receipt, payment, reservation, post_sale_receipt}
    document_numbering: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    # {default_body, header_html, footer_html, clauses: [...]}
    contract_templates: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    # {enabled, host, port, username, password, from_email, from_name, use_tls}
    email_config: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    # {enabled, provider, api_url, api_token, phone_number_id, default_from}
    whatsapp_config: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    # {api_key, map_id, default_center_lat, default_center_lng, default_zoom}
    google_maps_config: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    # {default_sla_minutes, default_mode, require_approval_for_discounts, ...}
    approval_defaults: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    # {enabled, frequency, retention_days, storage_path, notify_email}
    backup_settings: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    # {max_failed_login_attempts, lockout_minutes, session_timeout_minutes,
    #  password_min_length, require_password_change_days, max_upload_size_mb}
    security_settings: Mapped[dict | None] = mapped_column(JSONB, nullable=True)

    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    updated_by_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
