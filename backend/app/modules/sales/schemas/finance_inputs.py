from datetime import date
from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel, Field


class ContractCreate(BaseModel):
    sale_modality: str = Field(..., pattern='^(cash|installment)$')
    down_payment: Decimal = Field(default=Decimal('0'), ge=0)
    installment_count: int = Field(default=1, ge=1, le=120)
    total_amount: Decimal | None = Field(
        None,
        gt=0,
        description='Preço do negócio. Se omitido, usa o preço do lote.',
    )
    contract_date: date | None = None
    notes: str | None = Field(None, max_length=5000)
    plan_items: list[dict] | None = None
    confirm_significant_deviation: bool = False


class PaymentRegister(BaseModel):
    amount_paid: Decimal = Field(..., gt=0)
    payment_method: str | None = Field(None, max_length=50)
    bank_reference: str | None = Field(None, max_length=120)
    notes: str | None = Field(None, max_length=2000)
    allow_overpayment: bool = False
    discount_amount: Decimal = Field(default=Decimal('0'), ge=0)
    allocation_target: str | None = Field(
        None, pattern='^(penalty|interest|principal)$'
    )


class PlanItemInput(BaseModel):
    installment_number: int | None = None
    due_date: date
    amount_due: Decimal = Field(..., gt=0)
    notes: str | None = None
    sort_order: int = 0


class CustomPlanRequest(BaseModel):
    items: list[PlanItemInput] = Field(..., min_length=1)
    replace_future_only: bool = False


class InstallmentUpdateRequest(BaseModel):
    amount_due: Decimal | None = Field(None, gt=0)
    due_date: date | None = None
    notes: str | None = None


class InstallmentSplitRequest(BaseModel):
    parts: list[PlanItemInput] = Field(..., min_length=2)


class InstallmentMergeRequest(BaseModel):
    payment_ids: list[UUID] = Field(..., min_length=2)
    due_date: date
    amount_due: Decimal = Field(..., gt=0)
    notes: str | None = None


class RenegotiationRequest(BaseModel):
    items: list[PlanItemInput] = Field(..., min_length=1)
    reason: str | None = None


class CalendarGenerateRequest(BaseModel):
    frequency: str = Field(default='monthly')
    installment_count: int = Field(..., ge=1, le=120)
    start_date: date | None = None


class EarlySettlementRequest(BaseModel):
    payment_method: str = Field(..., min_length=1, max_length=50)
    bank_reference: str | None = Field(None, max_length=120)
    discount_amount: Decimal = Field(default=Decimal('0'), ge=0)
    notes: str | None = Field(None, max_length=2000)


class PaymentReversalRequest(BaseModel):
    reason: str = Field(..., min_length=3, max_length=2000)
    partial_amount: Decimal | None = Field(None, gt=0)


class ReceiptCancelRequest(BaseModel):
    reason: str = Field(..., min_length=3, max_length=2000)


class CashSessionOpenRequest(BaseModel):
    opening_balance: Decimal = Field(default=Decimal('0'), ge=0)
    notes: str | None = Field(None, max_length=2000)


class CashSessionCloseRequest(BaseModel):
    closing_balance: Decimal = Field(..., ge=0)
    notes: str | None = Field(None, max_length=2000)
