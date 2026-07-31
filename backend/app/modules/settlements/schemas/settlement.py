from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel, Field


class SettlementPaymentCreate(BaseModel):
    payment_date: date
    amount: Decimal = Field(gt=0)
    payment_method: str
    bank: str | None = None
    reference: str | None = None
    notes: str | None = None


class SettlementAttachmentResponse(BaseModel):
    id: UUID
    file_name: str
    mime_type: str | None = None
    file_size: int
    uploaded_by_id: UUID | None = None
    created_at: datetime

    model_config = {'from_attributes': True}


class SettlementPaymentResponse(BaseModel):
    id: UUID
    payment_date: date
    amount: Decimal
    payment_method: str
    payment_method_label: str
    bank: str | None = None
    reference: str | None = None
    notes: str | None = None
    registered_by_id: UUID | None = None
    registered_by_name: str | None = None
    created_at: datetime
    attachments: list[SettlementAttachmentResponse] = Field(default_factory=list)

    model_config = {'from_attributes': True}


class SettlementResponse(BaseModel):
    id: UUID
    development_id: UUID
    development_name: str
    lot_id: UUID
    lot_code: str
    client_id: UUID | None = None
    client_name: str | None = None
    contract_id: UUID | None = None
    contract_number: str | None = None
    workflow_instance_id: UUID
    workflow_reference: str | None = None
    commercial_agent_id: UUID | None = None
    commercial_agent_name: str | None = None
    sale_value: Decimal
    amount_due: Decimal
    amount_paid: Decimal
    remaining_balance: Decimal
    due_date: date | None = None
    status: str
    status_label: str
    is_overdue: bool = False
    created_at: datetime
    updated_at: datetime

    model_config = {'from_attributes': True}


class SettlementSummary(BaseModel):
    id: UUID
    lot_code: str
    client_name: str | None = None
    contract_number: str | None = None
    amount_due: Decimal
    amount_paid: Decimal
    remaining_balance: Decimal
    status: str
    status_label: str
    is_overdue: bool = False


class SettlementReconciliation(BaseModel):
    total_received_from_customers: Decimal
    total_owed_to_development_owners: Decimal
    total_already_paid: Decimal
    outstanding_balance: Decimal
    obligations_count: int
    paid_count: int
    pending_count: int
    partial_count: int
    overdue_count: int


class SettlementAlert(BaseModel):
    settlement_id: UUID
    lot_code: str
    client_name: str | None = None
    contract_number: str | None = None
    development_name: str
    remaining_balance: Decimal
    due_date: date | None = None
    days_overdue: int | None = None
    status: str
    workflow_instance_id: UUID
    workflow_reference: str | None = None


class DevelopmentSettlementSummary(BaseModel):
    development_id: UUID
    development_name: str
    obligations_count: int
    total_due: Decimal
    total_paid: Decimal
    outstanding: Decimal
    overdue_count: int
