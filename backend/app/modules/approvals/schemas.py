"""Schemas Pydantic do Approval Engine."""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class OperationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    code: str
    name: str
    description: str | None = None
    module: str
    is_active: bool
    created_at: datetime
    updated_at: datetime


class OperationCreate(BaseModel):
    code: str = Field(..., min_length=1, max_length=80)
    name: str = Field(..., min_length=1, max_length=160)
    description: str | None = None
    module: str = Field(..., min_length=1, max_length=60)
    is_active: bool = True


class EscalationLevelCreate(BaseModel):
    level_order: int = Field(..., ge=1)
    resolver_type: str = Field(..., min_length=1, max_length=30)
    resolver_value: str = Field(..., min_length=1, max_length=120)
    sla_minutes: int | None = Field(default=None, ge=1)


class EscalationLevelResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    path_id: UUID
    level_order: int
    resolver_type: str
    resolver_value: str
    sla_minutes: int | None = None


class EscalationPathCreate(BaseModel):
    code: str = Field(..., min_length=1, max_length=80)
    name: str = Field(..., min_length=1, max_length=160)
    description: str | None = None
    is_active: bool = True
    levels: list[EscalationLevelCreate] = Field(default_factory=list)


class EscalationPathResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    code: str
    name: str
    description: str | None = None
    is_active: bool
    levels: list[EscalationLevelResponse] = Field(default_factory=list)
    created_at: datetime
    updated_at: datetime


class PolicyStepCreate(BaseModel):
    step_order: int = Field(..., ge=1)
    name: str = Field(..., min_length=1, max_length=120)
    resolver_type: str = Field(..., min_length=1, max_length=30)
    resolver_value: str = Field(..., min_length=1, max_length=120)
    parallel_group: int | None = None
    required_approvals: int = Field(default=1, ge=1)
    sla_minutes: int | None = Field(default=None, ge=1)


class PolicyStepResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    policy_id: UUID
    step_order: int
    name: str
    resolver_type: str
    resolver_value: str
    parallel_group: int | None = None
    required_approvals: int
    sla_minutes: int | None = None


class PolicyCreate(BaseModel):
    code: str = Field(..., min_length=1, max_length=80)
    name: str = Field(..., min_length=1, max_length=160)
    description: str | None = None
    operation_code: str = Field(..., min_length=1, max_length=80)
    mode: Literal['sequential', 'parallel'] = 'sequential'
    is_active: bool = True
    priority: int = Field(default=100, ge=1)
    conditions: dict[str, Any] | None = None
    required_approvals: int = Field(default=1, ge=1)
    sla_minutes: int | None = Field(default=None, ge=1)
    escalation_path_id: UUID | None = None
    auto_execute: bool = True
    steps: list[PolicyStepCreate] = Field(default_factory=list)


class PolicyUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=160)
    description: str | None = None
    mode: Literal['sequential', 'parallel'] | None = None
    is_active: bool | None = None
    priority: int | None = Field(default=None, ge=1)
    conditions: dict[str, Any] | None = None
    required_approvals: int | None = Field(default=None, ge=1)
    sla_minutes: int | None = Field(default=None, ge=1)
    escalation_path_id: UUID | None = None
    auto_execute: bool | None = None
    steps: list[PolicyStepCreate] | None = None


class PolicyResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    code: str
    name: str
    description: str | None = None
    operation_code: str
    mode: str
    is_active: bool
    priority: int
    conditions: dict[str, Any] | None = None
    required_approvals: int
    sla_minutes: int | None = None
    escalation_path_id: UUID | None = None
    auto_execute: bool
    steps: list[PolicyStepResponse] = Field(default_factory=list)
    created_at: datetime
    updated_at: datetime


class DelegationCreate(BaseModel):
    from_user_id: UUID
    to_user_id: UUID
    starts_at: datetime
    ends_at: datetime
    reason: str | None = Field(default=None, max_length=255)


class DelegationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    from_user_id: UUID
    to_user_id: UUID
    starts_at: datetime
    ends_at: datetime
    reason: str | None = None
    is_active: bool
    from_user_name: str | None = None
    to_user_name: str | None = None
    created_at: datetime
    updated_at: datetime


class RequestStepResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    request_id: UUID
    step_order: int
    name: str
    status: str
    resolver_type: str
    resolver_value: str
    parallel_group: int | None = None
    required_approvals: int
    approval_count: int
    assignee_user_id: UUID | None = None
    assignee_name: str | None = None
    delegated_from_id: UUID | None = None
    sla_deadline_at: datetime | None = None
    completed_at: datetime | None = None
    reassignment_count: int = 0


class DecisionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    request_id: UUID
    step_id: UUID | None = None
    actor_id: UUID
    actor_name: str | None = None
    action: str
    comment: str | None = None
    created_at: datetime


class ExecutionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    request_id: UUID
    executed_by_id: UUID | None = None
    status: str
    result_payload: dict[str, Any] | None = None
    error_message: str | None = None
    created_at: datetime


class RequestResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    reference_number: str
    entity: str
    action: str
    operation_code: str
    request_metadata: dict[str, Any] | None = None
    lock_version: int
    approval_token: str | None = None
    token_expires_at: datetime | None = None
    idempotency_key: str | None = None
    policy_id: UUID | None = None
    subject_type: str
    subject_id: UUID
    status: str
    mode: str
    requested_by_id: UUID
    requested_by_name: str | None = None
    payload: dict[str, Any] | None = None
    context_snapshot: dict[str, Any] | None = None
    current_step_order: int
    escalation_level: int
    sla_deadline_at: datetime | None = None
    decided_at: datetime | None = None
    executed_at: datetime | None = None
    rejection_reason: str | None = None
    notes: str | None = None
    amount: Decimal | None = None
    steps: list[RequestStepResponse] = Field(default_factory=list)
    decisions: list[DecisionResponse] = Field(default_factory=list)
    execution: ExecutionResponse | None = None
    created_at: datetime
    updated_at: datetime


class DecideRequest(BaseModel):
    action: Literal['approve', 'reject']
    comment: str | None = None
    expected_version: int | None = None


class TokenDecideRequest(BaseModel):
    token: str = Field(..., min_length=1, max_length=64)
    action: Literal['approve', 'reject']
    comment: str | None = None


class ReassignRequest(BaseModel):
    resolver_type: str = Field(..., min_length=1, max_length=30)
    resolver_value: str = Field(..., min_length=1, max_length=120)


class SubmitRequest(BaseModel):
    notes: str | None = None


class KPIResponse(BaseModel):
    pending: int = 0
    approved: int = 0
    rejected: int = 0
    executed: int = 0
    cancelled: int = 0
    escalated: int = 0
    overdue: int = 0
    inbox_count: int = 0
    avg_decision_hours: float | None = None


class ProcessSlaResponse(BaseModel):
    escalated: int
    message: str
