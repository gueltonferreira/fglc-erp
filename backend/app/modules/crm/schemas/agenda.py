from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class AgendaEventBase(BaseModel):
    title: str = Field(min_length=2, max_length=255)
    description: str | None = None
    event_type: str = Field(min_length=2, max_length=30)
    scheduled_at: datetime
    duration_minutes: int = Field(default=60, ge=15, le=480)
    location: str | None = Field(default=None, max_length=255)
    lead_id: UUID | None = None
    assigned_to_id: UUID | None = None


class AgendaEventCreate(AgendaEventBase):
    pass


class AgendaEventUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=2, max_length=255)
    description: str | None = None
    event_type: str | None = Field(default=None, max_length=30)
    scheduled_at: datetime | None = None
    duration_minutes: int | None = Field(default=None, ge=15, le=480)
    location: str | None = Field(default=None, max_length=255)
    status: str | None = Field(default=None, max_length=30)
    lead_id: UUID | None = None
    assigned_to_id: UUID | None = None


class AgendaEventResponse(AgendaEventBase):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    status: str
    created_by_id: UUID | None = None
    assigned_to_name: str | None = None
    lead_name: str | None = None
    created_at: datetime
