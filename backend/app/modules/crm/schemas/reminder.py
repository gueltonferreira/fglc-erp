from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class ReminderBase(BaseModel):
    title: str = Field(min_length=2, max_length=255)
    message: str | None = None
    remind_at: datetime
    lead_id: UUID | None = None
    follow_up_id: UUID | None = None
    agenda_event_id: UUID | None = None
    user_id: UUID


class ReminderCreate(ReminderBase):
    pass


class ReminderResponse(ReminderBase):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    acknowledged_at: datetime | None = None
    is_active: bool
    created_by_id: UUID | None = None
    lead_name: str | None = None
    created_at: datetime
