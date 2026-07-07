from datetime import date, datetime
from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.modules.sales.schemas.sale import (
    ContractCreate,
    ContractResponse,
    ContractSummaryResponse,
    PaymentResponse,
)


class ContractCreateRequest(ContractCreate):
    workflow_instance_id: UUID | None = None
    reservation_id: UUID | None = None

    @model_validator(mode='after')
    def validate_source(self):
        if bool(self.workflow_instance_id) == bool(self.reservation_id):
            raise ValueError(
                'Indique workflow_instance_id ou reservation_id (apenas um)'
            )
        return self


class ContractUpdate(BaseModel):
    notes: str | None = Field(None, max_length=5000)
    contract_date: date | None = None


class ContractListItem(BaseModel):
    id: UUID
    contract_number: str
    status: str
    sale_modality: str
    contract_date: date
    client_id: UUID
    client_name: str | None
    lot_id: UUID
    lot_number: str | None
    development_name: str | None
    workflow_instance_id: UUID | None
    workflow_reference_number: str | None
    total_amount: Decimal
    total_paid: Decimal
    balance: Decimal
    created_at: datetime
    updated_at: datetime


class ContractDetailResponse(ContractResponse):
    notes: str | None = None
    cancelled_at: datetime | None = None
    client_name: str | None = None
    lot_number: str | None = None
    development_name: str | None = None
    workflow_reference_number: str | None = None
    seller_name: str | None = None
    summary: ContractSummaryResponse
