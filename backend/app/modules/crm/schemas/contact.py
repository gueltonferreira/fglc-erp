from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class ContactBase(BaseModel):
    contact_type: str = Field(min_length=2, max_length=30)
    subject: str = Field(min_length=2, max_length=255)
    notes: str | None = None
    contacted_at: datetime


class ContactCreate(ContactBase):
    lead_id: UUID


class ContactResponse(ContactBase):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    lead_id: UUID
    created_by_id: UUID | None = None
    created_by_name: str | None = None
    created_at: datetime
