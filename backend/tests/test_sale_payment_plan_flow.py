"""Fluxo Plano de Pagamentos — contract_signed → payment_plan → in_payment."""

import uuid
from decimal import Decimal

import pytest
from sqlalchemy import select

from app.core.database import AsyncSessionLocal
from app.core.permissions import PermissionCode
from app.models.real_estate import Lot
from app.models.user import User
from app.modules.crm.schemas.lead import LeadCreate
from app.modules.crm.services.lead_service import LeadService
from app.modules.finance.services.cash_service import CashService
from app.modules.sales.schemas.finance_inputs import CashSessionOpenRequest
from app.modules.sales.schemas.sale import ContractCreate, PaymentRegister
from app.modules.sales.services.contract_service import ContractService
from app.modules.sales.services.finance_helper import SaleFinanceHelper
from app.modules.workflow.definitions.sale_lot_states import SaleLotState
from app.modules.workflow.infrastructure.persistence import SqlAlchemyWorkflowRepository
from app.modules.workflow.schemas.workflow import WorkflowAdvanceRequest
from app.modules.workflow.services.sale_workflow_engine import SaleWorkflowEngine
from app.modules.workflow.services.sale_workflow_service import SaleWorkflowService
from app.services.dashboard_service import DashboardService

ADMIN_PERMS = {p.value for p in PermissionCode}
FINANCEIRO_PERMS = {
    PermissionCode.WORKFLOW_SALES_VIEW.value,
    PermissionCode.WORKFLOW_SALES_TRANSITION_FINANCIAL.value,
}
_repo = SqlAlchemyWorkflowRepository()


async def _workflow_at_contract_signed(session, suffix: str):
    admin = (
        await session.execute(select(User).where(User.email == 'admin@fglc.com'))
    ).scalar_one()
    if await CashService.get_open_session(session) is None:
        await CashService.open_session(
            session, CashSessionOpenRequest(opening_balance=Decimal('0')), user_id=admin.id
        )
        await session.commit()
    dev_id = (
        await session.execute(
            select(Lot.development_id).where(Lot.deleted_at.is_(None)).limit(1)
        )
    ).scalar_one()
    lot = Lot(
        development_id=dev_id,
        lot_number=f'PLAN-{suffix}',
        lot_type='residential',
        area=Decimal('100'),
        price=Decimal('400000'),
        status='available',
    )
    session.add(lot)
    await session.flush()
    lead = await LeadService.create(
        session,
        LeadCreate(
            full_name=f'Plan {suffix}',
            email=f'plan-{suffix}@example.com',
            phone='+258840000077',
            origin='website',
            development_id=dev_id,
            owner_id=admin.id,
        ),
        owner_id=admin.id,
    )
    await session.commit()
    wf = await SaleWorkflowService.get_latest_by_lead(session, lead.id)
    instance_id = wf.id
    for _ in range(3):
        inst = await SaleWorkflowService.get_by_id(session, instance_id)
        await SaleWorkflowEngine.advance(
            session,
            instance_id,
            WorkflowAdvanceRequest(expected_state=inst.current_state),
            user_id=admin.id,
            user_permissions=ADMIN_PERMS,
        )
        await session.commit()
    inst = await SaleWorkflowService.get_by_id(session, instance_id)
    await SaleWorkflowEngine.advance(
        session,
        instance_id,
        WorkflowAdvanceRequest(expected_state=inst.current_state, lot_id=lot.id),
        user_id=admin.id,
        user_permissions=ADMIN_PERMS,
    )
    await session.commit()
    inst = await SaleWorkflowService.get_by_id(session, instance_id)
    await SaleWorkflowEngine.advance(
        session,
        instance_id,
        WorkflowAdvanceRequest(
            expected_state=inst.current_state,
            contract=ContractCreate(
                sale_modality='installment',
                down_payment=Decimal('100000'),
                installment_count=3,
            ),
            payment=PaymentRegister(amount_paid=Decimal('100000'), payment_method='numerario'),
        ),
        user_id=admin.id,
        user_permissions=ADMIN_PERMS,
    )
    await session.commit()
    inst = await SaleWorkflowService.get_by_id(session, instance_id)
    await SaleWorkflowEngine.advance(
        session,
        instance_id,
        WorkflowAdvanceRequest(expected_state=inst.current_state),
        user_id=admin.id,
        user_permissions=ADMIN_PERMS,
    )
    await session.commit()
    inst = await SaleWorkflowService.get_by_id(session, instance_id)
    assert inst.current_state == SaleLotState.CONTRACT_SIGNED
    return admin.id, instance_id, lot.id


@pytest.mark.asyncio
async def test_reservation_creates_only_down_payment():
    suffix = uuid.uuid4().hex[:8]
    async with AsyncSessionLocal() as session:
        _, instance_id, _ = await _workflow_at_contract_signed(session, suffix)
        contract = await SaleFinanceHelper.get_contract_by_workflow(session, instance_id)
        assert contract is not None
        assert len(contract.payments) == 1
        assert contract.payments[0].installment_number is None
        assert contract.payments[0].status == 'paid'
        assert not ContractService.has_installment_schedule(contract)


@pytest.mark.asyncio
async def test_generate_payment_plan_creates_installments_and_advances_to_in_payment():
    suffix = uuid.uuid4().hex[:8]
    async with AsyncSessionLocal() as session:
        user_id, instance_id, _ = await _workflow_at_contract_signed(session, suffix)

        cmd = await SaleWorkflowEngine.get_command(
            session, instance_id, user_permissions=FINANCEIRO_PERMS
        )
        assert cmd.can_advance is True
        assert cmd.action_label == 'Gerar Plano de Pagamentos'

        inst = await SaleWorkflowService.get_by_id(session, instance_id)
        result = await SaleWorkflowEngine.advance(
            session,
            instance_id,
            WorkflowAdvanceRequest(expected_state=inst.current_state),
            user_id=user_id,
            user_permissions=FINANCEIRO_PERMS,
        )
        await session.commit()

        assert result.advanced is True
        assert result.workflow.current_state == SaleLotState.PAYMENT_PLAN
        assert 'payment_plan_generated' in result.operations

        contract = await SaleFinanceHelper.get_contract_by_workflow(session, instance_id)
        assert ContractService.has_installment_schedule(contract)
        assert len(contract.payments) == 4
        pending = [p for p in contract.payments if p.status == 'pending']
        assert len(pending) == 3

        inst = await SaleWorkflowService.get_by_id(session, instance_id)
        result2 = await SaleWorkflowEngine.advance(
            session,
            instance_id,
            WorkflowAdvanceRequest(expected_state=inst.current_state),
            user_id=user_id,
            user_permissions=FINANCEIRO_PERMS,
        )
        await session.commit()

        assert result2.advanced is True
        assert result2.workflow.current_state == SaleLotState.IN_PAYMENT
        contract = await SaleFinanceHelper.get_contract_by_workflow(session, instance_id)
        assert contract.status == 'active'

        await DashboardService.get_stats(session)
