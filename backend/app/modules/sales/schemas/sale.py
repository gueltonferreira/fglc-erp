from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field
from datetime import date, datetime


class ContractCreate(BaseModel):
    sale_modality: str = Field(..., pattern='^(cash|installment)$')
    down_payment: Decimal = Field(default=Decimal('0'), ge=0)
    installment_count: int = Field(default=1, ge=1, le=6)
    contract_date: date | None = None
    notes: str | None = Field(None, max_length=5000)


class PaymentRegister(BaseModel):
    amount_paid: Decimal = Field(..., gt=0)
    payment_method: str | None = Field(None, max_length=50)
    bank_reference: str | None = Field(None, max_length=120)
    notes: str | None = Field(None, max_length=2000)


class PaymentResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    payment_number: str
    installment_number: int | None
    due_date: date
    amount_due: Decimal
    amount_paid: Decimal
    status: str
    paid_at: datetime | None
    payment_method: str | None
    bank_reference: str | None


class ReceiptResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    receipt_number: str
    amount: Decimal
    issued_at: datetime
    status: str


class PaymentRegisterResponse(BaseModel):
    payment: PaymentResponse
    receipt: ReceiptResponse


class ContractResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    contract_number: str
    sale_modality: str
    client_id: UUID
    lot_id: UUID
    workflow_instance_id: UUID | None
    contract_date: date
    total_amount: Decimal
    down_payment: Decimal
    installment_count: int
    status: str
    signed_at: datetime | None
    payments: list[PaymentResponse] = Field(default_factory=list)


class ContractSummaryResponse(BaseModel):
    total_amount: Decimal
    total_paid: Decimal
    total_due: Decimal
    balance: Decimal
    is_fully_paid: bool
    down_payment_paid: bool
    payments_count: int
    paid_count: int


class SaleListItem(BaseModel):
    id: UUID
    reference_number: str
    current_state: str
    current_state_label: str
    lead_id: UUID | None
    client_id: UUID | None
    client_name: str | None
    lot_id: UUID | None
    lot_number: str | None
    development_name: str | None
    contract_id: UUID | None
    contract_number: str | None
    contract_status: str | None
    total_amount: Decimal | None
    total_paid: Decimal | None
    created_at: datetime
    updated_at: datetime


class SaleListResponse(BaseModel):
    items: list[SaleListItem]
    total: int
    skip: int
    limit: int


class SaleDetailResponse(BaseModel):
    workflow: dict
    contract: ContractResponse | None = None
    summary: ContractSummaryResponse | None = None
