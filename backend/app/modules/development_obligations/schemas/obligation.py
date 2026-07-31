from datetime import date, datetime
from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel, Field, field_validator

from app.modules.development_obligations.constants import (
    CALCULATION_RULE_FIXED_PER_SOLD_LOT,
    CALCULATION_RULE_TYPES,
    OBLIGATION_STATUSES,
    PAYMENT_METHODS,
)


class FixedPerSoldLotRuleConfig(BaseModel):
    amount_per_lot: Decimal = Field(gt=0, decimal_places=2)


class ObligationCreate(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    development_id: UUID
    description: str | None = None
    status: str = 'active'
    calculation_rule_type: str = CALCULATION_RULE_FIXED_PER_SOLD_LOT
    rule_config: dict

    @field_validator('calculation_rule_type')
    @classmethod
    def validate_rule_type(cls, value: str) -> str:
        if value not in CALCULATION_RULE_TYPES:
            raise ValueError('Tipo de regra de cálculo inválido')
        return value

    @field_validator('status')
    @classmethod
    def validate_status(cls, value: str) -> str:
        if value not in OBLIGATION_STATUSES:
            raise ValueError('Estado inválido')
        return value


class ObligationUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=200)
    description: str | None = None
    status: str | None = None
    calculation_rule_type: str | None = None
    rule_config: dict | None = None

    @field_validator('calculation_rule_type')
    @classmethod
    def validate_rule_type(cls, value: str | None) -> str | None:
        if value is not None and value not in CALCULATION_RULE_TYPES:
            raise ValueError('Tipo de regra de cálculo inválido')
        return value

    @field_validator('status')
    @classmethod
    def validate_status(cls, value: str | None) -> str | None:
        if value is not None and value not in OBLIGATION_STATUSES:
            raise ValueError('Estado inválido')
        return value


class ObligationBalance(BaseModel):
    sold_lots_count: int
    amount_per_lot: Decimal
    total_due: Decimal
    total_paid: Decimal
    outstanding: Decimal


class ObligationAttachmentResponse(BaseModel):
    id: UUID
    file_name: str
    mime_type: str | None
    file_size: int
    uploaded_by_id: UUID | None
    created_at: datetime


class ObligationPaymentResponse(BaseModel):
    id: UUID
    payment_date: date
    amount: Decimal
    payment_method: str
    payment_method_label: str
    bank: str | None
    reference: str | None
    notes: str | None
    registered_by_id: UUID | None
    registered_by_name: str | None = None
    created_at: datetime
    attachments: list[ObligationAttachmentResponse] = Field(default_factory=list)


class ObligationPaymentCreate(BaseModel):
    payment_date: date
    amount: Decimal = Field(gt=0, decimal_places=2)
    payment_method: str
    bank: str | None = None
    reference: str | None = None
    notes: str | None = None

    @field_validator('payment_method')
    @classmethod
    def validate_payment_method(cls, value: str) -> str:
        if value not in PAYMENT_METHODS:
            raise ValueError('Método de pagamento inválido')
        return value


class ObligationResponse(BaseModel):
    id: UUID
    name: str
    development_id: UUID
    development_name: str
    description: str | None
    status: str
    status_label: str
    calculation_rule_type: str
    calculation_rule_label: str
    rule_config: dict
    created_by_id: UUID | None
    updated_by_id: UUID | None
    created_at: datetime
    updated_at: datetime
    balance: ObligationBalance


class ObligationSummary(BaseModel):
    obligation_id: UUID
    name: str
    development_id: UUID
    development_name: str
    status: str
    total_due: Decimal
    total_paid: Decimal
    outstanding: Decimal
    sold_lots_count: int
    amount_per_lot: Decimal


class DevelopmentObligationDashboard(BaseModel):
    development_id: UUID
    development_name: str
    obligations: list[ObligationSummary]
