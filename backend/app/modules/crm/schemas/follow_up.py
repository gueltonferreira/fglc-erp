from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class FollowUpBase(BaseModel):
    title: str = Field(min_length=2, max_length=255)
    description: str | None = None
    due_at: datetime
    assigned_to_id: UUID | None = None


class FollowUpCreate(FollowUpBase):
    lead_id: UUID


class FollowUpUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=2, max_length=255)
    description: str | None = None
    due_at: datetime | None = None
    status: str | None = Field(default=None, max_length=30)
    assigned_to_id: UUID | None = None


class FollowUpResponse(FollowUpBase):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    lead_id: UUID
    status: str
    completed_at: datetime | None = None
    created_by_id: UUID | None = None
    assigned_to_name: str | None = None
    lead_name: str | None = None
    created_at: datetime
