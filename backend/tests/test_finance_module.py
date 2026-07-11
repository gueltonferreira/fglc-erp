"""Testes do módulo financeiro — calculadora, pagamentos, multas, estornos, caixa."""

import uuid
from datetime import date, timedelta
from decimal import Decimal

import pytest
from sqlalchemy import select

from app.core.database import AsyncSessionLocal
from app.core.permissions import PermissionCode
from app.models.real_estate import Lot
from app.models.user import User
from app.modules.crm.schemas.lead import LeadCreate
from app.modules.crm.services.lead_service import LeadService
from app.modules.finance.services.calculator import FinanceCalculator
from app.modules.finance.services.cash_service import CashService
from app.modules.finance.services.early_settlement_service import EarlySettlementService
from app.modules.finance.services.reversal_service import ReversalService
from app.modules.sales.schemas.finance_inputs import (
    CashSessionCloseRequest,
    CashSessionOpenRequest,
    EarlySettlementRequest,
    PaymentReversalRequest,
    PaymentRegister,
    ContractCreate,
)
from app.modules.sales.services.contract_service import ContractService
from app.modules.sales.services.finance_helper import SaleFinanceHelper
from app.modules.sales.services.payment_service import PaymentService
from app.modules.workflow.domain.exceptions import WorkflowRuleViolationError
from app.modules.workflow.infrastructure.persistence import SqlAlchemyWorkflowRepository
from app.modules.workflow.schemas.workflow import WorkflowAdvanceRequest
from app.modules.workflow.services.sale_workflow_engine import SaleWorkflowEngine
from app.modules.workflow.services.sale_workflow_service import SaleWorkflowService
from types import SimpleNamespace

_repo = SqlAlchemyWorkflowRepository()
ADMIN_PERMS = {p.value for p in PermissionCode}


def test_penalty_calculation():
    penalty = FinanceCalculator.calculate_penalty(
        Decimal('1000'),
        date.today() - timedelta(days=5),
    )
    assert penalty == Decimal('150.00')


def test_is_down_payment_null():
    assert FinanceCalculator.is_down_payment(None) is True
    assert FinanceCalculator.is_down_payment(1) is False


def test_amount_owed_with_penalty():
    payment = SimpleNamespace(
        status='pending',
        original_amount=Decimal('1000'),
        amount_due=Decimal('1000'),
        current_balance=Decimal('1150'),
        amount_paid=Decimal('0'),
        accrued_interest=Decimal('0'),
        penalty_amount=Decimal('150'),
        discount_amount=Decimal('0'),
        due_date=date.today() - timedelta(days=1),
        deleted_at=None,
    )
    assert FinanceCalculator.amount_owed(payment) == Decimal('1150.00')


def test_is_fully_paid_requires_all_installments():
    contract = SimpleNamespace(
        payments=[
            SimpleNamespace(
                deleted_at=None,
                status='paid',
                original_amount=Decimal('500'),
                amount_due=Decimal('500'),
                current_balance=Decimal('0'),
                amount_paid=Decimal('500'),
                accrued_interest=Decimal('0'),
                penalty_amount=Decimal('0'),
                discount_amount=Decimal('0'),
                due_date=date.today(),
                installment_number=1,
                sort_order=1,
            ),
            SimpleNamespace(
                deleted_at=None,
                status='partial',
                original_amount=Decimal('500'),
                amount_due=Decimal('500'),
                current_balance=Decimal('300'),
                amount_paid=Decimal('200'),
                accrued_interest=Decimal('0'),
                penalty_amount=Decimal('0'),
                discount_amount=Decimal('0'),
                due_date=date.today(),
                installment_number=2,
                sort_order=2,
            ),
        ]
    )
    assert FinanceCalculator.is_fully_paid(contract) is False


async def _new_lead(session, suffix: str):
    admin = (
        await session.execute(select(User).where(User.email == 'admin@fglc.com'))
    ).scalar_one()
    dev_id = (
        await session.execute(
            select(Lot.development_id).where(Lot.deleted_at.is_(None)).limit(1)
        )
    ).scalar_one()
    lot = Lot(
        development_id=dev_id,
        lot_number=f'FN-{suffix}',
        lot_type='residential',
        area=Decimal('100'),
        price=Decimal('300000'),
        status='available',
    )
    session.add(lot)
    await session.flush()
    lead = await LeadService.create(
        session,
        LeadCreate(
            full_name=f'Finance {suffix}',
            email=f'finance-{suffix}@example.com',
            phone='+258840000088',
            origin='website',
            development_id=dev_id,
            owner_id=admin.id,
        ),
        owner_id=admin.id,
    )
    await session.commit()
    wf = await SaleWorkflowService.get_latest_by_lead(session, lead.id)
    return admin.id, wf.id, lot.id


async def _ensure_cash(session, user_id):
    if await CashService.get_open_session(session) is None:
        await CashService.open_session(
            session, CashSessionOpenRequest(opening_balance=Decimal('0')), user_id=user_id
        )
        await session.commit()


async def _advance_to_reservation(session, instance_id, lot_id, user_id):
    for _ in range(3):
        inst = await _repo.get_by_id(session, instance_id)
        await SaleWorkflowEngine.advance(
            session,
            instance_id,
            WorkflowAdvanceRequest(expected_state=inst.current_state),
            user_id=user_id,
            user_permissions=ADMIN_PERMS,
        )
        await session.commit()
    inst = await _repo.get_by_id(session, instance_id)
    await SaleWorkflowEngine.advance(
        session,
        instance_id,
        WorkflowAdvanceRequest(expected_state=inst.current_state, lot_id=lot_id),
        user_id=user_id,
        user_permissions=ADMIN_PERMS,
    )
    await session.commit()


async def _close_cash_if_open(session, user_id):
    open_sess = await CashService.get_open_session(session)
    if open_sess:
        await CashService.close_session(
            session,
            open_sess.id,
            CashSessionCloseRequest(closing_balance=open_sess.opening_balance),
            user_id=user_id,
        )
        await session.commit()


async def _contract_at_reservation(session, user_id, instance_id, lot_id):
    await _ensure_cash(session, user_id)
    await _advance_to_reservation(session, instance_id, lot_id, user_id)
    workflow = await _repo.get_by_id(session, instance_id)
    return workflow


@pytest.mark.asyncio
async def test_finance_integration_scenarios():
    """Cenários financeiros integrados num único teste (evita conflitos de event loop)."""

    # partial payment and completion
    suffix = uuid.uuid4().hex[:8]
    async with AsyncSessionLocal() as session:
        user_id, instance_id, lot_id = await _new_lead(session, suffix)
        await _ensure_cash(session, user_id)
        for _ in range(3):
            inst = await _repo.get_by_id(session, instance_id)
            await SaleWorkflowEngine.advance(
                session,
                instance_id,
                WorkflowAdvanceRequest(expected_state=inst.current_state),
                user_id=user_id,
                user_permissions=ADMIN_PERMS,
            )
            await session.commit()
        inst = await _repo.get_by_id(session, instance_id)
        await SaleWorkflowEngine.advance(
            session,
            instance_id,
            WorkflowAdvanceRequest(expected_state=inst.current_state, lot_id=lot_id),
            user_id=user_id,
            user_permissions=ADMIN_PERMS,
        )
        await session.commit()
        inst = await _repo.get_by_id(session, instance_id)
        down = Decimal('60000')
        await SaleWorkflowEngine.advance(
            session,
            instance_id,
            WorkflowAdvanceRequest(
                expected_state=inst.current_state,
                contract=ContractCreate(
                    sale_modality='installment',
                    down_payment=down,
                    installment_count=2,
                ),
                payment=PaymentRegister(amount_paid=down, payment_method='transferencia'),
            ),
            user_id=user_id,
            user_permissions=ADMIN_PERMS,
        )
        await session.commit()
        contract = await SaleFinanceHelper.get_contract_by_workflow(session, instance_id)
        for _ in range(3):
            inst = await _repo.get_by_id(session, instance_id)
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
        partial = installment.amount_due / 2
        await PaymentService.register_payment(
            session,
            contract.id,
            installment.id,
            PaymentRegister(amount_paid=partial, payment_method='transferencia'),
            user_id=user_id,
        )
        await session.commit()
        await session.refresh(installment)
        assert installment.status == 'partial'
        remaining = FinanceCalculator.amount_owed(installment)
        await PaymentService.register_payment(
            session,
            contract.id,
            installment.id,
            PaymentRegister(amount_paid=remaining, payment_method='transferencia'),
            user_id=user_id,
        )
        await session.commit()
        await session.refresh(installment)
        assert installment.status == 'paid'

    # overpayment requires confirmation
    suffix = uuid.uuid4().hex[:8]
    async with AsyncSessionLocal() as session:
        user_id, instance_id, lot_id = await _new_lead(session, suffix)
        workflow = await _contract_at_reservation(session, user_id, instance_id, lot_id)
        lot = await session.get(Lot, lot_id)
        contract = await ContractService.create_for_workflow(
            session,
            workflow,
            ContractCreate(sale_modality='cash', down_payment=lot.price, installment_count=1),
            seller_id=user_id,
        )
        await session.commit()
        payment = contract.payments[0]
        with pytest.raises(WorkflowRuleViolationError, match='excede'):
            await PaymentService.register_payment(
                session,
                contract.id,
                payment.id,
                PaymentRegister(
                    amount_paid=payment.amount_due + Decimal('100'),
                    payment_method='transferencia',
                ),
                user_id=user_id,
                skip_workflow_check=True,
            )

    # cash session required for numerario
    suffix = uuid.uuid4().hex[:8]
    async with AsyncSessionLocal() as session:
        user_id, instance_id, lot_id = await _new_lead(session, suffix)
        workflow = await _contract_at_reservation(session, user_id, instance_id, lot_id)
        lot = await session.get(Lot, lot_id)
        contract = await ContractService.create_for_workflow(
            session,
            workflow,
            ContractCreate(sale_modality='cash', down_payment=lot.price, installment_count=1),
            seller_id=user_id,
        )
        await session.commit()
        await _close_cash_if_open(session, user_id)
        payment = contract.payments[0]
        with pytest.raises(WorkflowRuleViolationError, match='Caixa'):
            await PaymentService.register_payment(
                session,
                contract.id,
                payment.id,
                PaymentRegister(amount_paid=payment.amount_due, payment_method='numerario'),
                user_id=user_id,
                skip_workflow_check=True,
            )

    # payment reversal
    suffix = uuid.uuid4().hex[:8]
    async with AsyncSessionLocal() as session:
        user_id, instance_id, lot_id = await _new_lead(session, suffix)
        workflow = await _contract_at_reservation(session, user_id, instance_id, lot_id)
        lot = await session.get(Lot, lot_id)
        contract = await ContractService.create_for_workflow(
            session,
            workflow,
            ContractCreate(sale_modality='cash', down_payment=lot.price, installment_count=1),
            seller_id=user_id,
        )
        payment = contract.payments[0]
        await PaymentService.register_payment(
            session,
            contract.id,
            payment.id,
            PaymentRegister(amount_paid=payment.amount_due, payment_method='transferencia'),
            user_id=user_id,
            skip_workflow_check=True,
        )
        await session.commit()
        reversed_payment = await ReversalService.reverse_payment(
            session,
            payment.id,
            PaymentReversalRequest(reason='Erro de registo'),
            user_id=user_id,
        )
        assert reversed_payment.status == 'refunded'
        assert reversed_payment.amount_paid == Decimal('0')

    # early settlement with discount
    suffix = uuid.uuid4().hex[:8]
    async with AsyncSessionLocal() as session:
        user_id, instance_id, lot_id = await _new_lead(session, suffix)
        await _contract_at_reservation(session, user_id, instance_id, lot_id)
        workflow = await _repo.get_by_id(session, instance_id)
        contract = await ContractService.create_for_workflow(
            session,
            workflow,
            ContractCreate(
                sale_modality='installment',
                down_payment=Decimal('50000'),
                installment_count=2,
            ),
            seller_id=user_id,
        )
        down = next(p for p in contract.payments if p.installment_number is None)
        await PaymentService.register_payment(
            session,
            contract.id,
            down.id,
            PaymentRegister(amount_paid=down.amount_due, payment_method='transferencia'),
            user_id=user_id,
            skip_workflow_check=True,
        )
        await ContractService.ensure_payment_plan(session, contract)
        await session.commit()
        await EarlySettlementService.settle(
            session,
            contract.id,
            EarlySettlementRequest(
                payment_method='transferencia',
                discount_amount=Decimal('1000'),
            ),
            user_id=user_id,
        )
        await session.commit()
        contract = await SaleFinanceHelper.get_contract_with_payments(session, contract.id)
        assert SaleFinanceHelper.is_fully_paid(contract)

    # double payment rejected
    suffix = uuid.uuid4().hex[:8]
    async with AsyncSessionLocal() as session:
        user_id, instance_id, lot_id = await _new_lead(session, suffix)
        workflow = await _contract_at_reservation(session, user_id, instance_id, lot_id)
        lot = await session.get(Lot, lot_id)
        contract = await ContractService.create_for_workflow(
            session,
            workflow,
            ContractCreate(sale_modality='cash', down_payment=lot.price, installment_count=1),
            seller_id=user_id,
        )
        payment = contract.payments[0]
        await PaymentService.register_payment(
            session,
            contract.id,
            payment.id,
            PaymentRegister(amount_paid=payment.amount_due, payment_method='transferencia'),
            user_id=user_id,
            skip_workflow_check=True,
        )
        await session.commit()
        with pytest.raises(WorkflowRuleViolationError, match='já está paga'):
            await PaymentService.register_payment(
                session,
                contract.id,
                payment.id,
                PaymentRegister(amount_paid=Decimal('1'), payment_method='transferencia'),
                user_id=user_id,
                skip_workflow_check=True,
            )
