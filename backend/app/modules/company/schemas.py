"""Pydantic schemas for Company Configuration."""

from __future__ import annotations

from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator


class BankAccountInput(BaseModel):
    bank_name: str = Field(..., min_length=1, max_length=120)
    account_name: str | None = Field(default=None, max_length=160)
    account_number: str = Field(..., min_length=1, max_length=60)
    iban: str | None = Field(default=None, max_length=60)
    swift: str | None = Field(default=None, max_length=20)
    currency: str = Field(default='MZN', min_length=3, max_length=3)
    is_default: bool = False


class CompanySettingsUpdate(BaseModel):
    legal_name: str | None = Field(default=None, min_length=1, max_length=200)
    trade_name: str | None = Field(default=None, min_length=1, max_length=200)
    nuit: str | None = Field(default=None, max_length=20)
    commercial_registry: str | None = Field(default=None, max_length=80)
    industry: str | None = Field(default=None, max_length=120)
    founded_year: int | None = Field(default=None, ge=1800, le=2100)
    description: str | None = None

    logo_url: str | None = Field(default=None, max_length=500)
    favicon_url: str | None = Field(default=None, max_length=500)
    primary_color: str | None = Field(default=None, max_length=20)
    secondary_color: str | None = Field(default=None, max_length=20)
    accent_color: str | None = Field(default=None, max_length=20)

    address_line1: str | None = Field(default=None, max_length=255)
    address_line2: str | None = Field(default=None, max_length=255)
    city: str | None = Field(default=None, max_length=120)
    province: str | None = Field(default=None, max_length=120)
    postal_code: str | None = Field(default=None, max_length=30)
    country: str | None = Field(default=None, min_length=2, max_length=120)

    phone: str | None = Field(default=None, max_length=40)
    mobile: str | None = Field(default=None, max_length=40)
    email: EmailStr | None = None
    support_email: EmailStr | None = None
    website: str | None = Field(default=None, max_length=255)

    banking: list[BankAccountInput] | list[dict[str, Any]] | None = None
    financial_defaults: dict[str, Any] | None = None
    document_numbering: dict[str, Any] | None = None
    contract_templates: dict[str, Any] | None = None
    email_config: dict[str, Any] | None = None
    whatsapp_config: dict[str, Any] | None = None
    google_maps_config: dict[str, Any] | None = None
    approval_defaults: dict[str, Any] | None = None
    backup_settings: dict[str, Any] | None = None
    security_settings: dict[str, Any] | None = None

    @field_validator('nuit')
    @classmethod
    def validate_nuit(cls, value: str | None) -> str | None:
        if value is None or value == '':
            return None
        cleaned = value.strip().replace(' ', '')
        if not cleaned.isdigit() or not (9 <= len(cleaned) <= 20):
            raise ValueError('NUIT deve conter apenas dígitos (9–20 caracteres)')
        return cleaned

    @field_validator('primary_color', 'secondary_color', 'accent_color')
    @classmethod
    def validate_color(cls, value: str | None) -> str | None:
        if value is None or value == '':
            return value
        if not value.startswith('#') or len(value) not in (4, 7):
            raise ValueError('Cor deve estar no formato #RGB ou #RRGGBB')
        return value.upper() if len(value) == 7 else value


class CompanySettingsSectionUpdate(BaseModel):
    """Partial update of a single JSONB section (dict or list for banking)."""

    data: dict[str, Any] | list[Any] = Field(...)


class CompanySettingsResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    legal_name: str
    trade_name: str
    nuit: str | None = None
    commercial_registry: str | None = None
    industry: str | None = None
    founded_year: int | None = None
    description: str | None = None
    logo_url: str | None = None
    favicon_url: str | None = None
    primary_color: str
    secondary_color: str
    accent_color: str | None = None
    address_line1: str | None = None
    address_line2: str | None = None
    city: str | None = None
    province: str | None = None
    postal_code: str | None = None
    country: str
    phone: str | None = None
    mobile: str | None = None
    email: str | None = None
    support_email: str | None = None
    website: str | None = None
    banking: list[Any] | dict[str, Any] | None = None
    financial_defaults: dict[str, Any] | None = None
    document_numbering: dict[str, Any] | None = None
    contract_templates: dict[str, Any] | None = None
    email_config: dict[str, Any] | None = None
    whatsapp_config: dict[str, Any] | None = None
    google_maps_config: dict[str, Any] | None = None
    approval_defaults: dict[str, Any] | None = None
    backup_settings: dict[str, Any] | None = None
    security_settings: dict[str, Any] | None = None
    is_active: bool
    updated_by_id: UUID | None = None
    created_at: datetime
    updated_at: datetime


class CompanyBrandingPublicResponse(BaseModel):
    """Safe public subset for login / chrome."""

    legal_name: str
    trade_name: str
    logo_url: str | None = None
    favicon_url: str | None = None
    primary_color: str
    secondary_color: str
    accent_color: str | None = None
    phone: str | None = None
    email: str | None = None
    website: str | None = None
    country: str
