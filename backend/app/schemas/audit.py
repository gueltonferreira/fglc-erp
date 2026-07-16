from datetime import datetime
from uuid import UUID

from pydantic import BaseModel


class AuditLogResponse(BaseModel):
    id: UUID
    user_id: UUID | None
    user_name: str | None = None
    action: str
    entity_name: str
    entity_id: UUID | None
    old_values: dict | None
    new_values: dict | None
    created_at: datetime

    model_config = {'from_attributes': True}
