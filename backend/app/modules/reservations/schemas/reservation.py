from datetime import date
from uuid import UUID

from pydantic import BaseModel, Field


class ReservationCreate(BaseModel):
    client_id: UUID
    lot_id: UUID
    lead_id: UUID | None = None
    workflow_instance_id: UUID | None = None
    valid_until: date | None = None
    notes: str | None = Field(None, max_length=2000)


class ReservationResponse(BaseModel):
    id: UUID
    reservation_number: str
    client_id: UUID
    lot_id: UUID
    lead_id: UUID | None
    workflow_instance_id: UUID | None
    seller_id: UUID | None
    valid_until: date | None
    status: str
    notes: str | None
    cancelled_at: str | None = None
    created_at: str
    updated_at: str
    client_name: str | None = None
    lot_number: str | None = None
    development_name: str | None = None
    seller_name: str | None = None

    model_config = {'from_attributes': True}
