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


class ContractPriceChangeRequest(BaseModel):
    total_amount: Decimal = Field(..., gt=0)
    down_payment: Decimal | None = Field(None, ge=0)
    reason: str = Field(..., min_length=3, max_length=2000)
    confirm_significant_deviation: bool = False


class DealPriceHistoryEntry(BaseModel):
    version: int
    previous_amount: str | None = None
    new_amount: str
    previous_down_payment: str | None = None
    new_down_payment: str | None = None
    user_id: str | None = None
    user_email: str | None = None
    role: str | None = None
    changed_at: str
    reason: str
    workflow_step: str | None = None
    workflow_instance_id: str | None = None
    contract_id: str | None = None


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
    has_administrative_price_change: bool = False
    price_version: int = 0
    price_change_history: list[DealPriceHistoryEntry] = Field(default_factory=list)
    lot_price: Decimal | None = None
    price_locked_after_payment: bool = False
