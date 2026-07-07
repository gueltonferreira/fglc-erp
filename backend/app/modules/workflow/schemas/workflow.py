from datetime import datetime
from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator


class WorkflowTransitionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    from_state: str
    to_state: str
    user_id: UUID | None
    user_name: str | None = None
    transitioned_at: datetime
    observations: str | None = None
    location_label: str | None = None
    latitude: Decimal | None = None
    longitude: Decimal | None = None
    document_ids: list[UUID] = Field(default_factory=list)
    metadata_json: dict | None = None


class WorkflowInstanceResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    reference_number: str
    workflow_type: str
    workflow_name: str | None = None
    current_state: str
    current_state_label: str
    subject_type: str
    subject_id: UUID
    lead_id: UUID | None = None
    client_id: UUID | None = None
    lot_id: UUID | None = None
    development_id: UUID | None = None
    owner_id: UUID | None = None
    owner_name: str | None = None
    started_by_id: UUID | None = None
    version: int = 1
    completed_at: datetime | None = None
    cancelled_at: datetime | None = None
    cancelled_reason: str | None = None
    created_at: datetime
    updated_at: datetime
    transitions: list[WorkflowTransitionResponse] = Field(default_factory=list)


class AllowedTransition(BaseModel):
    state: str
    label: str
    requires_financial_permission: bool = False


class AllowedTransitionsResponse(BaseModel):
    current_state: str
    current_state_label: str
    allowed: list[AllowedTransition]


class WorkflowDefinitionResponse(BaseModel):
    code: str
    name: str
    version: int
    initial_state: str
    states: list[dict]


class StartWorkflowRequest(BaseModel):
    workflow_type: str = Field(..., min_length=1, max_length=50)
    subject_type: str = Field(..., min_length=1, max_length=80)
    subject_id: UUID
    context: dict | None = None


class TransitionWorkflowRequest(BaseModel):
    to_state: str = Field(..., min_length=1, max_length=50)
    observations: str | None = Field(None, max_length=5000)
    document_ids: list[UUID] = Field(default_factory=list)
    latitude: Decimal | None = None
    longitude: Decimal | None = None
    location_label: str | None = Field(None, max_length=255)
    metadata: dict | None = None


class SaleWorkflowStart(BaseModel):
    lead_id: UUID
    lot_id: UUID | None = None


class SaleWorkflowLink(BaseModel):
    client_id: UUID | None = None
    lot_id: UUID | None = None
    development_id: UUID | None = None


class SaleWorkflowTransition(TransitionWorkflowRequest):
    reason: str | None = Field(None, max_length=2000, deprecated=True)

    @model_validator(mode='after')
    def map_legacy_reason(self):
        if self.reason and not self.observations:
            self.observations = self.reason
        return self
