from datetime import datetime
from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.modules.sales.schemas.finance_inputs import ContractCreate, PaymentRegister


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


class ReserveFromLotRequest(BaseModel):
    """Inicia venda a partir de um lote disponível (mapa GIS / ficha do lote)."""

    lot_id: UUID
    client_id: UUID | None = None
    full_name: str | None = Field(default=None, min_length=2, max_length=255)
    email: str | None = None
    phone: str | None = Field(default=None, max_length=50)
    notes: str | None = None

    @model_validator(mode='after')
    def require_client_or_name(self):
        if not self.client_id and not self.full_name:
            raise ValueError('Indique um cliente existente ou o nome para criar o lead')
        return self


class SaleWorkflowLink(BaseModel):
    client_id: UUID | None = None
    lot_id: UUID | None = None
    development_id: UUID | None = None


class WorkflowAvailableLotItem(BaseModel):
    id: UUID
    development_id: UUID
    lot_number: str
    block: str | None = None
    lot_type: str
    width: Decimal | None = None
    length: Decimal | None = None
    area: Decimal
    price: Decimal
    status: str
    registry_number: str | None = None
    development_name: str | None = None
    development_code: str | None = None


class WorkflowAvailableLotsResponse(BaseModel):
    items: list[WorkflowAvailableLotItem]
    total: int
    development_id: UUID | None = None
    development_name: str | None = None
    fallback_all_developments: bool = False


class WorkflowAdvanceRequest(BaseModel):
    observations: str | None = Field(None, max_length=5000)
    document_ids: list[UUID] = Field(default_factory=list)
    metadata: dict | None = None
    expected_state: str = Field(
        ...,
        max_length=50,
        description='Estado actual do negócio no cliente — obrigatório para evitar avanços duplicados',
    )
    lot_id: UUID | None = None
    contract: ContractCreate | None = None
    payment: PaymentRegister | None = None


class WorkflowCommandResponse(BaseModel):
    workflow_id: UUID
    current_state: str
    current_state_label: str
    action_label: str
    can_advance: bool
    requires_payload: str | None = None
    blockers: list[str] = Field(default_factory=list)
    next_state: str | None = None
    required_permission: str | None = None
    finance_task: dict | None = None


class WorkflowAdvanceResult(BaseModel):
    workflow: WorkflowInstanceResponse
    operations: list[str] = Field(default_factory=list)
    advanced: bool = True
    message: str | None = None


class SaleWorkflowTransition(TransitionWorkflowRequest):
    reason: str | None = Field(None, max_length=2000, deprecated=True)

    @model_validator(mode='after')
    def map_legacy_reason(self):
        if self.reason and not self.observations:
            self.observations = self.reason
        return self
