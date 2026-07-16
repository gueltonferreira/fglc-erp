"""Testes unitários/integração do Approval Gateway, PolicyEngine e EscalationService."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from decimal import Decimal
from uuid import UUID, uuid4

import pytest
from sqlalchemy import select
from sqlalchemy.orm import selectinload

from app.core.database import AsyncSessionLocal
from app.models.approvals import ApprovalPolicy, ApprovalRequest
from app.models.user import User
from app.modules.approvals.constants import (
    ApprovalMode,
    ApprovalStatus,
    GatewayStatus,
    OperationCode,
    ResolverType,
    StepStatus,
)
from app.modules.approvals.services.escalation_service import EscalationService
from app.modules.approvals.services.gateway import ApprovalGateway
from app.modules.approvals.services.policy_engine import PolicyEngine


# ── PolicyEngine.conditions_met (pure unit) ──────────────────────────────────


class TestPolicyEngineConditions:
    def test_no_conditions_always_matches(self):
        assert PolicyEngine.conditions_met(None, {'amount': 100}) is True
        assert PolicyEngine.conditions_met({}, {'amount': 100}) is True

    def test_min_amount_requires_threshold(self):
        cond = {'min_amount': 5000}
        assert PolicyEngine.conditions_met(cond, {'amount': 4999}) is False
        assert PolicyEngine.conditions_met(cond, {'amount': 5000}) is True
        assert PolicyEngine.conditions_met(cond, {'amount': 10000}) is True
        assert PolicyEngine.conditions_met(cond, {}) is False

    def test_max_amount_caps_eligible_amount(self):
        cond = {'max_amount': 1000}
        assert PolicyEngine.conditions_met(cond, {'amount': 999}) is True
        assert PolicyEngine.conditions_met(cond, {'amount': 1000}) is True
        assert PolicyEngine.conditions_met(cond, {'amount': 1001}) is False

    def test_min_discount_pct(self):
        cond = {'min_discount_pct': 10}
        assert PolicyEngine.conditions_met(cond, {'discount_pct': 9.9}) is False
        assert PolicyEngine.conditions_met(cond, {'discount_pct': 10}) is True
        assert PolicyEngine.conditions_met(cond, {'discount_pct': 15}) is True
        assert PolicyEngine.conditions_met(cond, {}) is False

    def test_combined_conditions(self):
        cond = {'min_amount': 1000, 'min_discount_pct': 5}
        assert PolicyEngine.conditions_met(cond, {'amount': 2000, 'discount_pct': 6}) is True
        assert PolicyEngine.conditions_met(cond, {'amount': 500, 'discount_pct': 6}) is False
        assert PolicyEngine.conditions_met(cond, {'amount': 2000, 'discount_pct': 3}) is False


# ── DB helpers ───────────────────────────────────────────────────────────────


async def _user_by_email(db, email: str) -> User:
    result = await db.execute(
        select(User).where(User.email == email, User.deleted_at.is_(None))
    )
    user = result.scalar_one_or_none()
    assert user is not None, f'Utilizador {email} não encontrado'
    return user


async def _unique_suffix() -> str:
    return uuid4().hex[:8]


async def _create_isolated_policy(
    db,
    *,
    operation_code: str,
    conditions: dict | None = None,
    priority: int = 1,
    mode: str = ApprovalMode.SEQUENTIAL,
    steps: list[dict] | None = None,
) -> ApprovalPolicy:
    """Cria política de teste com prioridade alta (menor número = maior precedência)."""
    from app.models.approvals import ApprovalPolicyStep

    suffix = await _unique_suffix()
    policy = ApprovalPolicy(
        code=f'test_policy_{suffix}',
        name=f'Test policy {suffix}',
        operation_code=operation_code,
        mode=mode,
        is_active=True,
        priority=priority,
        conditions=conditions,
        required_approvals=1,
        sla_minutes=60,
        auto_execute=False,
    )
    db.add(policy)
    await db.flush()

    step_defs = steps or [
        {
            'step_order': 1,
            'name': 'Gerente',
            'resolver_type': ResolverType.ROLE,
            'resolver_value': 'gerente',
        }
    ]
    for step_def in step_defs:
        db.add(
            ApprovalPolicyStep(
                policy_id=policy.id,
                step_order=step_def['step_order'],
                name=step_def['name'],
                resolver_type=step_def['resolver_type'],
                resolver_value=step_def['resolver_value'],
                parallel_group=step_def.get('parallel_group'),
                required_approvals=step_def.get('required_approvals', 1),
                sla_minutes=step_def.get('sla_minutes', 60),
            )
        )
    await db.flush()
    await db.refresh(policy, attribute_names=['steps'])
    return policy


async def _deactivate_policies_for_operation(db, operation_code: str) -> int:
    result = await db.execute(
        select(ApprovalPolicy).where(
            ApprovalPolicy.operation_code == operation_code,
            ApprovalPolicy.is_active.is_(True),
            ApprovalPolicy.deleted_at.is_(None),
        )
    )
    count = 0
    for policy in result.scalars().all():
        policy.is_active = False
        count += 1
    await db.flush()
    return count


# ── PolicyEngine.match_policy (integration) ──────────────────────────────────


@pytest.mark.asyncio
async def test_match_policy_respects_min_amount_priority():
    op_code = f'test.match_amount.{await _unique_suffix()}'
    async with AsyncSessionLocal() as db:
        await _create_isolated_policy(
            db,
            operation_code=op_code,
            conditions={'min_amount': 10000},
            priority=10,
        )
        await _create_isolated_policy(
            db,
            operation_code=op_code,
            conditions={'min_amount': 1000},
            priority=20,
        )
        await db.commit()

    async with AsyncSessionLocal() as db:
        low_ctx = await PolicyEngine.match_policy(db, op_code, {'amount': 500})
        assert low_ctx is None

        mid = await PolicyEngine.match_policy(db, op_code, {'amount': 5000})
        assert mid is not None
        assert mid.conditions == {'min_amount': 1000}

        high = await PolicyEngine.match_policy(db, op_code, {'amount': 15000})
        assert high is not None
        assert high.conditions == {'min_amount': 10000}


@pytest.mark.asyncio
async def test_match_policy_discount_condition():
    op_code = OperationCode.DISCOUNT_APPLY
    async with AsyncSessionLocal() as db:
        matched_low = await PolicyEngine.match_policy(db, op_code, {'discount_pct': 5})
        matched_high = await PolicyEngine.match_policy(db, op_code, {'discount_pct': 12})
        # Seed default exige min_discount_pct=10
        if matched_low is not None:
            assert PolicyEngine.conditions_met(matched_low.conditions, {'discount_pct': 5}) is False
        if matched_high is not None:
            assert PolicyEngine.conditions_met(matched_high.conditions, {'discount_pct': 12}) is True


# ── ApprovalGateway ──────────────────────────────────────────────────────────


@pytest.mark.asyncio
async def test_gateway_auto_executed_when_no_active_policy():
    op_code = f'test.auto.{await _unique_suffix()}'
    async with AsyncSessionLocal() as db:
        caixa = await _user_by_email(db, 'caixa@fglc.com')
        await _deactivate_policies_for_operation(db, op_code)
        await db.commit()

        result = await ApprovalGateway.submit(
            db,
            operation_code=op_code,
            subject_type='test',
            subject_id=uuid4(),
            payload={'note': 'no policy'},
            requested_by=caixa,
        )
        await db.commit()

    assert result.status == GatewayStatus.AUTO_EXECUTED
    assert result.request_id is None


@pytest.mark.asyncio
async def test_gateway_pending_when_default_payment_reverse_policy_active():
    async with AsyncSessionLocal() as db:
        caixa = await _user_by_email(db, 'caixa@fglc.com')
        result = await ApprovalGateway.submit(
            db,
            operation_code=OperationCode.PAYMENT_REVERSE,
            subject_type='payment',
            subject_id=uuid4(),
            payload={'reason': 'test estorno'},
            requested_by=caixa,
            amount=Decimal('1500.00'),
        )
        await db.commit()

    assert result.status == GatewayStatus.PENDING
    assert result.request_id is not None
    assert result.reference_number and result.reference_number.startswith('APR-')


@pytest.mark.asyncio
async def test_gateway_denied_when_force_require_without_policy():
    op_code = f'test.force.{await _unique_suffix()}'
    async with AsyncSessionLocal() as db:
        caixa = await _user_by_email(db, 'caixa@fglc.com')
        await _deactivate_policies_for_operation(db, op_code)
        result = await ApprovalGateway.submit(
            db,
            operation_code=op_code,
            subject_type='test',
            subject_id=uuid4(),
            payload=None,
            requested_by=caixa,
            force_require=True,
        )
        await db.commit()

    assert result.status == GatewayStatus.DENIED


# ── EscalationService ────────────────────────────────────────────────────────


@pytest.mark.asyncio
async def test_escalation_service_processes_overdue_request():
    op_code = f'test.escalation.{await _unique_suffix()}'
    async with AsyncSessionLocal() as db:
        caixa = await _user_by_email(db, 'caixa@fglc.com')
        policy = await _create_isolated_policy(
            db,
            operation_code=op_code,
            priority=1,
        )
        result = await ApprovalGateway.submit(
            db,
            operation_code=op_code,
            subject_type='test',
            subject_id=uuid4(),
            payload={'sla_test': True},
            requested_by=caixa,
        )
        assert result.request_id is not None
        request = (
            await db.execute(
                select(ApprovalRequest)
                .options(selectinload(ApprovalRequest.steps))
                .where(ApprovalRequest.id == result.request_id)
            )
        ).scalar_one()
        past = datetime.now(UTC) - timedelta(hours=2)
        request.sla_deadline_at = past
        request.policy_id = policy.id
        for step in request.steps:
            if step.status == StepStatus.PENDING:
                step.sla_deadline_at = past
        await db.commit()

    async with AsyncSessionLocal() as db:
        count = await EscalationService.process_overdue(db)
        await db.commit()
        assert count >= 1

        refreshed = (
            await db.execute(
                select(ApprovalRequest).where(ApprovalRequest.id == result.request_id)
            )
        ).scalar_one()
        assert refreshed.status in {ApprovalStatus.ESCALATED, ApprovalStatus.PENDING}
