"""Testes do motor financeiro — parciais, receivables, juros, renegociação."""

import uuid
from datetime import date, timedelta
from decimal import Decimal

import pytest
from sqlalchemy import select

from app.core.database import AsyncSessionLocal
from app.core.permissions import PermissionCode
from app.models.finance_receivables import Receivable
from app.models.real_estate import Lot
from app.models.user import User
from app.modules.crm.schemas.lead import LeadCreate
from app.modules.crm.services.lead_service import LeadService
from app.modules.finance.services.calculator import FinanceCalculator
from app.modules.finance.services.cash_service import CashService
from app.modules.finance.services.interest_engine import InterestEngine
from app.modules.finance.services.plan_service import PlanService
from app.modules.finance.services.receivable_service import ReceivableService
from app.modules.finance.services.renegotiation_service import RenegotiationService
from app.modules.sales.schemas.finance_inputs import CashSessionOpenRequest, PaymentRegister
from app.modules.sales.schemas.sale import ContractCreate
from app.modules.sales.services.finance_helper import SaleFinanceHelper
from app.modules.sales.services.payment_service import PaymentService
from app.modules.workflow.definitions.sale_lot_states import SaleLotState
from app.modules.workflow.schemas.workflow import WorkflowAdvanceRequest
from app.modules.workflow.services.sale_workflow_engine import SaleWorkflowEngine
from app.modules.workflow.services.sale_workflow_service import SaleWorkflowService
from tests.test_sale_payment_plan_flow import _workflow_at_contract_signed

ADMIN_PERMS = {p.value for p in PermissionCode}


@pytest.mark.asyncio
async def test_partial_payment_creates_receivable_and_keeps_installment():
    suffix = uuid.uuid4().hex[:8]
    async with AsyncSessionLocal() as session:
        user_id, instance_id, _ = await _workflow_at_contract_signed(session, suffix)
        inst = await SaleWorkflowService.get_by_id(session, instance_id)
        await SaleWorkflowEngine.advance(
            session,
            instance_id,
            WorkflowAdvanceRequest(expected_state=inst.current_state),
            user_id=user_id,
            user_permissions=ADMIN_PERMS,
        )
        await session.commit()
        inst = await SaleWorkflowService.get_by_id(session, instance_id)
        await SaleWorkflowEngine.advance(
            session,
            instance_id,
            WorkflowAdvanceRequest(expected_state=inst.current_state),
            user_id=user_id,
            user_permissions=ADMIN_PERMS,
        )
        await session.commit()

        contract = await SaleFinanceHelper.get_contract_by_workflow(session, instance_id)
        installment = next(
            p for p in contract.payments if p.installment_number == 1 and p.status == 'pending'
        )
        partial_amount = installment.original_amount / 2

        payment, receipt = await PaymentService.register_payment(
            session,
            contract.id,
            installment.id,
            PaymentRegister(amount_paid=partial_amount, payment_method='numerario'),
            user_id=user_id,
            skip_workflow_check=True,
        )
        await session.commit()

        assert payment.status == 'partial'
        assert payment.current_balance == installment.original_amount - partial_amount
        assert receipt.amount == partial_amount

        receivables = await ReceivableService.list_open_for_contract(session, contract.id)
        assert len(receivables) >= 1
        rcv = next(r for r in receivables if r.payment_id == installment.id)
        assert rcv.principal_balance == payment.current_balance
        assert rcv.status in {'open', 'partial'}

        open_payment = SaleWorkflowEngine._next_pending_payment(contract)
        assert open_payment.id == installment.id


@pytest.mark.asyncio
async def test_interest_engine_simple():
    from types import SimpleNamespace

    payment = SimpleNamespace(
        status='overdue',
        due_date=date.today() - timedelta(days=30),
        original_amount=Decimal('10000'),
        amount_due=Decimal('10000'),
        amount_paid=Decimal('0'),
        accrued_interest=Decimal('0'),
        penalty_amount=Decimal('0'),
    )
    dev = SimpleNamespace(finance_config={'interest_type': 'simple', 'interest_rate': '0.02'})
    interest, penalty = InterestEngine.accrue_for_payment(payment, dev)
    assert interest > Decimal('0')


@pytest.mark.asyncio
async def test_flexible_plan_validation():
    suffix = uuid.uuid4().hex[:8]
    async with AsyncSessionLocal() as session:
        _, instance_id, _ = await _workflow_at_contract_signed(session, suffix)
        contract = await SaleFinanceHelper.get_contract_by_workflow(session, instance_id)
        items = [
            {'installment_number': None, 'due_date': contract.contract_date, 'amount_due': contract.down_payment},
            {'installment_number': 1, 'due_date': date.today(), 'amount_due': Decimal('5000')},
            {'installment_number': 2, 'due_date': date.today(), 'amount_due': Decimal('10000')},
            {'installment_number': 3, 'due_date': date.today(), 'amount_due': Decimal('8500')},
        ]
        remaining = contract.total_amount - contract.down_payment - Decimal('5000') - Decimal('10000') - Decimal('8500')
        items.append({
            'installment_number': 4,
            'due_date': date.today(),
            'amount_due': remaining,
        })
        PlanService.validate_plan_sum(contract, items)
        created = await PlanService.apply_custom_plan(
            session, contract, items, user_id=None, replace_future_only=True
        )
        await session.commit()
        assert len(created) >= 4


@pytest.mark.asyncio
async def test_workflow_does_not_block_on_partial_payment():
    suffix = uuid.uuid4().hex[:8]
    async with AsyncSessionLocal() as session:
        user_id, instance_id, _ = await _workflow_at_contract_signed(session, suffix)
        for _ in range(2):
            inst = await SaleWorkflowService.get_by_id(session, instance_id)
            await SaleWorkflowEngine.advance(
                session,
                instance_id,
                WorkflowAdvanceRequest(expected_state=inst.current_state),
                user_id=user_id,
                user_permissions=ADMIN_PERMS,
            )
            await session.commit()
        inst = await SaleWorkflowService.get_by_id(session, instance_id)
        assert inst.current_state == SaleLotState.IN_PAYMENT

        contract = await SaleFinanceHelper.get_contract_by_workflow(session, instance_id)
        installment = SaleWorkflowEngine._next_pending_payment(contract)
        partial = installment.original_amount * Decimal('0.6')
        result = await SaleWorkflowEngine.advance(
            session,
            instance_id,
            WorkflowAdvanceRequest(
                expected_state=inst.current_state,
                payment=PaymentRegister(amount_paid=partial, payment_method='numerario'),
            ),
            user_id=user_id,
            user_permissions=ADMIN_PERMS,
        )
        await session.commit()
        assert result.advanced is False
        assert 'payment_registered' in result.operations
        inst = await SaleWorkflowService.get_by_id(session, instance_id)
        assert inst.current_state == SaleLotState.IN_PAYMENT
