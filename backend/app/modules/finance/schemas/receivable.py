from datetime import date, datetime
from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from app.modules.finance.constants import PAYMENT_STATUS_LABELS


class ReceivableResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    reference_number: str
    contract_id: UUID
    payment_id: UUID
    principal_balance: Decimal
    interest_balance: Decimal
    penalty_balance: Decimal
    discount_amount: Decimal
    total_balance: Decimal
    due_date: date
    origin: str
    status: str
    days_overdue: int = 0
    payment_number: str | None = None
    installment_number: int | None = None


class FinancialEventResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    event_type: str
    amount: Decimal | None
    notes: str | None
    metadata_json: dict | None
    created_at: datetime


class PlanSummaryResponse(BaseModel):
    total_contracted: str
    total_paid: str
    balance: str
    total_interest: str
    total_penalties: str
    installments_count: int
    open_count: int


class PlanItemResponse(BaseModel):
    installment_number: int | None
    due_date: date
    amount_due: Decimal
    notes: str | None = None
    sort_order: int = 0
