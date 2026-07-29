"""Schemas for identity module APIs (Phase 2.3)."""

from __future__ import annotations

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, EmailStr, Field


class GlobalUserOut(BaseModel):
    id: UUID
    email: str
    full_name: str
    phone: str | None = None
    status: str
    email_verified_at: datetime | None = None
    last_login_at: datetime | None = None
    must_change_password: bool = False
    mfa_enabled: bool = False

    class Config:
        from_attributes = True


class GlobalUserUpdate(BaseModel):
    full_name: str | None = None
    phone: str | None = None


class MembershipOut(BaseModel):
    id: UUID
    tenant_id: UUID
    global_user_id: UUID
    status: str
    is_owner: bool
    default_role_code: str | None = None
    joined_at: datetime | None = None
    invited_at: datetime | None = None

    class Config:
        from_attributes = True


class TenantListItem(BaseModel):
    tenant_id: str
    tenant_name: str
    tenant_slug: str
    membership_id: str
    is_owner: bool
    role_code: str | None = None


class InvitationCreate(BaseModel):
    email: EmailStr
    role_codes: list[str] | None = None


class InvitationOut(BaseModel):
    id: UUID
    tenant_id: UUID
    email: str
    role_codes: list[str] | None = None
    status: str
    expires_at: datetime
    accepted_at: datetime | None = None

    class Config:
        from_attributes = True


class InvitationAccept(BaseModel):
    token: str
    password: str | None = None
    full_name: str | None = None


class SelectTenantRequest(BaseModel):
    tenant_id: UUID


class TokensResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    tenant_id: str
    tenant_slug: str
    membership_id: str
    role: str | None = None
    permissions: list[str] = []


class RolesUpdate(BaseModel):
    role_ids: list[UUID]
