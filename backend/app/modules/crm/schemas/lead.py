from datetime import datetime
from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, EmailStr, Field


class LeadBase(BaseModel):
    full_name: str = Field(min_length=2, max_length=255)
    email: EmailStr | None = None
    phone: str | None = Field(default=None, max_length=50)
    origin: str = Field(min_length=2, max_length=50)
    interest: str | None = None
    budget: Decimal | None = Field(default=None, ge=0)
    status: str = Field(default='new', max_length=30)
    development_id: UUID | None = None
    owner_id: UUID | None = None
    notes: str | None = None
    lost_reason: str | None = None


class LeadCreate(LeadBase):
    """client_id opcional: associa imediatamente um cliente existente ao lead."""

    client_id: UUID | None = None


class LeadUpdate(BaseModel):
    full_name: str | None = Field(default=None, min_length=2, max_length=255)
    email: EmailStr | None = None
    phone: str | None = Field(default=None, max_length=50)
    origin: str | None = Field(default=None, max_length=50)
    interest: str | None = None
    budget: Decimal | None = Field(default=None, ge=0)
    status: str | None = Field(default=None, max_length=30)
    development_id: UUID | None = None
    owner_id: UUID | None = None
    notes: str | None = None
    lost_reason: str | None = None


class LeadStatusUpdate(BaseModel):
    status: str = Field(min_length=2, max_length=30)
    lost_reason: str | None = None


class LeadResponse(LeadBase):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    lead_number: str
    client_id: UUID | None = None
    converted_at: datetime | None = None
    created_at: datetime
    updated_at: datetime
    development_name: str | None = None
    owner_name: str | None = None
    client_number: str | None = None


class PipelineColumn(BaseModel):
    status: str
    label: str
    leads: list[LeadResponse]


class PipelineResponse(BaseModel):
    columns: list[PipelineColumn]
    total: int


class LeadConvertResponse(BaseModel):
    lead: LeadResponse
    client_id: UUID
    client_number: str
    message: str
