from datetime import UTC, date, datetime
from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.audit_service import AuditService
from app.models.post_sale import PostSaleCharge, PostSaleReceipt, PostSaleService
from app.models.workflow import WorkflowInstance
from app.modules.documentation.constants import POST_SALE_SERVICE_STATUSES, POST_SALE_SERVICE_TYPES
from app.modules.workflow.domain.exceptions import WorkflowNotFoundError, WorkflowRuleViolationError


class PostSaleChargeResponse(BaseModel):
    id: UUID
    charge_number: str
    amount_due: Decimal
    amount_paid: Decimal
    status: str
    paid_at: datetime | None
    payment_method: str | None
    bank_reference: str | None

    model_config = {'from_attributes': True}


class PostSaleReceiptResponse(BaseModel):
    id: UUID
    receipt_number: str
    amount: Decimal
    issued_at: datetime
    status: str

    model_config = {'from_attributes': True}


class PostSaleServiceResponse(BaseModel):
    id: UUID
    reference_number: str
    service_type: str
    service_type_label: str
    client_id: UUID
    lot_id: UUID
    workflow_instance_id: UUID | None
    amount: Decimal
    responsible_id: UUID | None
    due_date: date | None
    status: str
    status_label: str
    handled_by_fglc: bool
    notes: str | None
    completed_at: datetime | None
    created_at: datetime
    charges: list[PostSaleChargeResponse] = Field(default_factory=list)

    model_config = {'from_attributes': True}


class PostSaleServiceCreate(BaseModel):
    service_type: str
    client_id: UUID
    lot_id: UUID
    workflow_instance_id: UUID | None = None
    amount: Decimal = Decimal('0')
    responsible_id: UUID | None = None
    due_date: date | None = None
    handled_by_fglc: bool = True
    notes: str | None = None


class DuatRequest(BaseModel):
    workflow_instance_id: UUID
    handled_by_fglc: bool
    amount: Decimal = Decimal('0')
    due_date: date | None = None
    notes: str | None = None


class PostSalePaymentRegister(BaseModel):
    amount_paid: Decimal
    payment_method: str | None = 'numerario'
    bank_reference: str | None = None
    notes: str | None = None


class PostSaleServiceUpdate(BaseModel):
    responsible_id: UUID | None = None
    due_date: date | None = None
    notes: str | None = None
    status: str | None = None
