from datetime import date, datetime
from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from app.modules.sales.schemas.finance_inputs import ContractCreate, PaymentRegister
from app.modules.workflow.schemas.workflow import WorkflowInstanceResponse
from app.modules.reservations.schemas.reservation import ReservationResponse
from app.modules.settlements.schemas.settlement import SettlementResponse

__all__ = [
    'ContractCreate',
    'PaymentRegister',
    'PaymentResponse',
    'ReceiptResponse',
    'PaymentRegisterResponse',
    'ContractResponse',
    'ContractSummaryResponse',
    'SaleListItem',
    'SaleListResponse',
    'SaleDetailResponse',
]


class PaymentResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    payment_number: str
    installment_number: int | None
    due_date: date
    original_amount: Decimal | None = None
    amount_due: Decimal
    current_balance: Decimal | None = None
    amount_paid: Decimal
    accrued_interest: Decimal = Decimal('0')
    penalty_amount: Decimal = Decimal('0')
    discount_amount: Decimal = Decimal('0')
    status: str
    paid_at: datetime | None
    liquidated_at: datetime | None = None
    payment_method: str | None
    bank_reference: str | None
    notes: str | None = None
    sort_order: int = 0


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
    can_change_price: bool = False
    has_administrative_price_change: bool = False
    price_version: int = 0
    price_change_history: list[dict] = Field(default_factory=list)
    lot_price: Decimal | None = None
    price_locked_after_payment: bool = False


class ContractSummaryResponse(BaseModel):
    total_amount: Decimal
    total_paid: Decimal
    total_due: Decimal
    balance: Decimal
    total_penalties: Decimal = Decimal('0')
    total_interest: Decimal = Decimal('0')
    total_outstanding: Decimal = Decimal('0')
    is_fully_paid: bool
    down_payment_paid: bool
    payments_count: int
    paid_count: int
    overdue_count: int = 0
    open_receivables_count: int = 0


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
    workflow: WorkflowInstanceResponse
    reservation: ReservationResponse | None = None
    contract: ContractResponse | None = None
    summary: ContractSummaryResponse | None = None
    settlement: SettlementResponse | None = None
