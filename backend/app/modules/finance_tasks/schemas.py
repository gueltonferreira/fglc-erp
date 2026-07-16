"""Finance Task schemas — Sales ↔ Cashier handoff."""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel, Field

from app.modules.sales.schemas.finance_inputs import ContractCreate, PaymentRegister
from app.modules.workflow.schemas.workflow import WorkflowAdvanceResult


class FinanceTaskCreateHandoff(BaseModel):
    """Sales creates contract conditions (optional if already exists) and handoff."""

    expected_state: str = Field(..., max_length=50)
    contract: ContractCreate | None = None
    notes: str | None = Field(None, max_length=2000)


class FinanceTaskConfirmRequest(BaseModel):
    payment: PaymentRegister
    notes: str | None = Field(None, max_length=2000)


class FinanceTaskResponse(BaseModel):
    id: UUID
    task_code: str
    task_type: str
    status: str
    responsible_department: str
    workflow_instance_id: UUID
    contract_id: UUID | None = None
    client_id: UUID
    lot_id: UUID
    salesperson_id: UUID
    salesperson_name: str | None = None
    client_name: str | None = None
    lot_number: str | None = None
    workflow_reference: str | None = None
    expected_amount: Decimal
    payment_modality: str
    notes: str | None = None
    payment_id: UUID | None = None
    receipt_id: UUID | None = None
    completed_by_id: UUID | None = None
    completed_at: datetime | None = None
    created_at: datetime
    updated_at: datetime

    model_config = {'from_attributes': True}


class FinanceTaskConfirmResult(BaseModel):
    task: FinanceTaskResponse
    advance: WorkflowAdvanceResult
