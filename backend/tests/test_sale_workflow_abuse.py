"""Cenários de abuso do fluxo comercial — devem ser rejeitados."""

import uuid
from decimal import Decimal

import pytest
from pydantic import ValidationError
from sqlalchemy import select

from app.core.database import AsyncSessionLocal
from app.core.permissions import PermissionCode
from app.models.crm import Lead
from app.models.real_estate import Lot
from app.models.user import User
from app.modules.crm.constants import LeadStatus
from app.modules.crm.schemas.lead import LeadCreate
from app.modules.crm.services.lead_service import LeadService
from app.modules.finance.services.cash_service import CashService
from app.modules.sales.schemas.finance_inputs import CashSessionOpenRequest
from app.modules.sales.schemas.sale import ContractCreate, PaymentRegister
from app.modules.sales.services.contract_service import ContractService
from app.modules.sales.services.finance_helper import SaleFinanceHelper
from app.modules.sales.services.payment_service import PaymentService
from app.modules.workflow.definitions.sale_lot import SALE_LOT_DEFINITION
from app.modules.workflow.definitions.sale_lot_states import SaleLotState, next_state
from app.modules.workflow.domain.exceptions import (
    InvalidTransitionError,
    WorkflowConflictError,
    WorkflowRuleViolationError,
)
from app.modules.workflow.infrastructure.persistence import SqlAlchemyWorkflowRepository
from app.modules.workflow.schemas.workflow import WorkflowAdvanceRequest
from app.modules.workflow.services.sale_workflow_engine import SaleWorkflowEngine
from app.modules.workflow.services.sale_workflow_service import SaleWorkflowService
from app.services.lot_service import LotService
from app.schemas.lot import LotUpdate

_repo = SqlAlchemyWorkflowRepository()
ADMIN_PERMS = {p.value for p in PermissionCode}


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


async def _advance_to_entrada(session, instance_id, lot_id, user_id):
    await _ensure_cash(session, user_id)
    await _advance_to_reservation(session, instance_id, lot_id, user_id)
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
                installment_count=1,
            ),
            payment=PaymentRegister(amount_paid=down, payment_method='numerario'),
        ),
        user_id=user_id,
        user_permissions=ADMIN_PERMS,
    )
    await session.commit()


async def _advance_to_paid_off(session, instance_id, lot_id, user_id):
    await _advance_to_entrada(session, instance_id, lot_id, user_id)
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
    for p in [x for x in contract.payments if x.status == 'pending']:
        inst = await _repo.get_by_id(session, instance_id)
        await SaleWorkflowEngine.advance(
            session,
            instance_id,
            WorkflowAdvanceRequest(
                expected_state=inst.current_state,
                payment=PaymentRegister(amount_paid=p.amount_due, payment_method='numerario'),
            ),
            user_id=user_id,
            user_permissions=ADMIN_PERMS,
        )
        await session.commit()


async def _new_lead_and_lot(session, suffix: str):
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
        lot_number=f'AB-{suffix}',
        lot_type='residential',
        area=Decimal('100'),
        price=Decimal('200000'),
        status='available',
    )
    session.add(lot)
    await session.flush()
    lead = await LeadService.create(
        session,
        LeadCreate(
            full_name=f'Abuse {suffix}',
            email=f'abuse-{suffix}@example.com',
            phone='+258840000099',
            origin='website',
            development_id=dev_id,
            owner_id=admin.id,
        ),
        owner_id=admin.id,
    )
    await session.commit()
    wf = await SaleWorkflowService.get_latest_by_lead(session, lead.id)
    return admin.id, wf.id, lot.id


def test_skip_state_rejected():
    with pytest.raises(InvalidTransitionError):
        SALE_LOT_DEFINITION.validate_transition(
            SaleLotState.LEAD, SaleLotState.RESERVATION
        )


@pytest.mark.asyncio
async def test_abuse_scenarios_integration():
    """Executa cenários de abuso em sequência (evita conflitos de event loop)."""

    # stale expected_state
    suffix = uuid.uuid4().hex[:8]
    async with AsyncSessionLocal() as session:
        user_id, instance_id, _ = await _new_lead_and_lot(session, suffix)
        with pytest.raises(WorkflowConflictError):
            await SaleWorkflowEngine.advance(
                session,
                instance_id,
                WorkflowAdvanceRequest(expected_state='visit_scheduled'),
                user_id=user_id,
                user_permissions=ADMIN_PERMS,
            )

    # missing expected_state (double-click / API abuse)
    suffix = uuid.uuid4().hex[:8]
    with pytest.raises(ValidationError):
        WorkflowAdvanceRequest()

    # insufficient permissions (comercial cannot advance financial phase)
    suffix = uuid.uuid4().hex[:8]
    comercial_perms = {
        PermissionCode.WORKFLOW_SALES_VIEW.value,
        PermissionCode.WORKFLOW_SALES_TRANSITION.value,
    }
    async with AsyncSessionLocal() as session:
        user_id, instance_id, lot_id = await _new_lead_and_lot(session, suffix)
        await _advance_to_entrada(session, instance_id, lot_id, user_id)
        inst = await _repo.get_by_id(session, instance_id)
        with pytest.raises(WorkflowRuleViolationError, match='Sem permissão'):
            await SaleWorkflowEngine.advance(
                session,
                instance_id,
                WorkflowAdvanceRequest(expected_state=inst.current_state),
                user_id=user_id,
                user_permissions=comercial_perms,
            )

    # skip quitacao without full payment (direct transition abuse)
    suffix = uuid.uuid4().hex[:8]
    async with AsyncSessionLocal() as session:
        user_id, instance_id, lot_id = await _new_lead_and_lot(session, suffix)
        await _advance_to_entrada(session, instance_id, lot_id, user_id)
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
        with pytest.raises(WorkflowRuleViolationError, match='integralmente'):
            await SaleWorkflowService.transition(
                session,
                instance_id,
                to_state=SaleLotState.PAID_OFF,
                user_id=user_id,
            )

    # cancel after paid_off
    suffix = uuid.uuid4().hex[:8]
    async with AsyncSessionLocal() as session:
        user_id, instance_id, lot_id = await _new_lead_and_lot(session, suffix)
        await _advance_to_paid_off(session, instance_id, lot_id, user_id)
        with pytest.raises(WorkflowRuleViolationError, match='cancelar'):
            await SaleWorkflowService.transition(
                session,
                instance_id,
                to_state=SaleLotState.CANCELLED,
                user_id=user_id,
                observations='Tentativa inválida',
            )

    # duplicate contract
    suffix = uuid.uuid4().hex[:8]
    async with AsyncSessionLocal() as session:
        user_id, instance_id, lot_id = await _new_lead_and_lot(session, suffix)
        await _advance_to_entrada(session, instance_id, lot_id, user_id)
        workflow = await _repo.get_by_id(session, instance_id)
        with pytest.raises(WorkflowRuleViolationError, match='Já existe contrato'):
            await ContractService.create_for_workflow(
                session,
                workflow,
                ContractCreate(sale_modality='cash', down_payment=Decimal('0'), installment_count=1),
                seller_id=user_id,
            )

    # double payment
    suffix = uuid.uuid4().hex[:8]
    async with AsyncSessionLocal() as session:
        user_id, instance_id, lot_id = await _new_lead_and_lot(session, suffix)
        await _advance_to_entrada(session, instance_id, lot_id, user_id)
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
        pending = next(p for p in contract.payments if p.status == 'pending')
        await PaymentService.register_payment(
            session,
            contract.id,
            pending.id,
            PaymentRegister(amount_paid=pending.amount_due, payment_method='numerario'),
            user_id=user_id,
        )
        await session.commit()
        with pytest.raises(WorkflowRuleViolationError, match='já está paga'):
            await PaymentService.register_payment(
                session,
                contract.id,
                pending.id,
                PaymentRegister(amount_paid=pending.amount_due, payment_method='numerario'),
                user_id=user_id,
            )

    # lot delete when reserved
    suffix = uuid.uuid4().hex[:8]
    async with AsyncSessionLocal() as session:
        user_id, instance_id, lot_id = await _new_lead_and_lot(session, suffix)
        await _advance_to_reservation(session, instance_id, lot_id, user_id)
        lot = await session.get(Lot, lot_id)
        with pytest.raises(ValueError, match='eliminar'):
            await LotService.soft_delete(session, lot)

    # lot manual status change
    suffix = uuid.uuid4().hex[:8]
    async with AsyncSessionLocal() as session:
        user_id, instance_id, lot_id = await _new_lead_and_lot(session, suffix)
        await _advance_to_reservation(session, instance_id, lot_id, user_id)
        lot = await session.get(Lot, lot_id)
        with pytest.raises(ValueError, match='fluxo de venda'):
            await LotService.update(session, lot, LotUpdate(status='available'))

    # lead sync skip
    suffix = uuid.uuid4().hex[:8]
    async with AsyncSessionLocal() as session:
        user_id, _, _ = await _new_lead_and_lot(session, suffix)
        lead = (
            await session.execute(
                select(Lead).where(Lead.email == f'abuse-{suffix}@example.com')
            )
        ).scalar_one()
        with pytest.raises(ValueError, match='saltar etapas'):
            await LeadService.update_status(
                session, lead, LeadStatus.RESERVATION, user_id=user_id
            )


BRANCHING_STATES = frozenset({
    SaleLotState.RESERVATION,
    SaleLotState.PAID_OFF,
    SaleLotState.CONTRACT_SIGNED,
})


def test_next_state_only_one_step():
    for state in SALE_LOT_DEFINITION.transitions:
        if state in {SaleLotState.COMPLETED, SaleLotState.CANCELLED}:
            continue
        nxt = next_state(state)
        if nxt:
            allowed = SALE_LOT_DEFINITION.transitions[state]
            assert nxt in allowed
            non_cancel = [t for t in allowed if t != SaleLotState.CANCELLED]
            if state in BRANCHING_STATES:
                assert len(non_cancel) >= 2
            else:
                assert len(non_cancel) == 1
