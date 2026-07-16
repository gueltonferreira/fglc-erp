"""Testes dos dois caminhos oficiais do workflow comercial."""
import uuid

import pytest
from decimal import Decimal

from app.core.database import AsyncSessionLocal
from app.models.real_estate import Lot
from app.modules.sales.schemas.sale import ContractCreate, PaymentRegister
from app.modules.sales.services.finance_helper import SaleFinanceHelper
from app.modules.workflow.definitions.sale_lot_states import SaleLotState, next_state
from app.modules.workflow.domain.sale_lot_paths import (
    PAYMENT_PATH_FULL_CASH,
    PAYMENT_PATH_PARTIAL,
    next_state_for_path,
    resolve_payment_path,
    workflow_path,
)
from app.modules.workflow.schemas.workflow import WorkflowAdvanceRequest
from app.modules.workflow.services.sale_workflow_engine import SaleWorkflowEngine
from app.modules.workflow.infrastructure.persistence import SqlAlchemyWorkflowRepository

_repo = SqlAlchemyWorkflowRepository()

ADMIN_PERMS = frozenset({
    'workflow.sales.transition',
    'workflow.sales.transition.financial',
    'workflow.sales.transition.delivery',
    'workflow.sales.transition.legal',
    'contracts.create',
    'payments.create',
    'finance_tasks.confirm',
    'finance_tasks.create',
    'reservations.create',
})


def test_partial_path_unchanged():
    assert next_state(SaleLotState.RESERVATION, PAYMENT_PATH_PARTIAL) == SaleLotState.ENTRADA_RECEBIDA
    assert next_state(SaleLotState.CONTRACT_SIGNED, PAYMENT_PATH_PARTIAL) == SaleLotState.PAYMENT_PLAN
    assert SaleLotState.ENTRADA_RECEBIDA in workflow_path(PAYMENT_PATH_PARTIAL)


def test_full_cash_path_skips_installment_states():
    path = workflow_path(PAYMENT_PATH_FULL_CASH)
    assert SaleLotState.PAID_OFF in path
    assert SaleLotState.CONTRACT_SIGNED in path
    assert SaleLotState.ENTRADA_RECEBIDA not in path
    assert SaleLotState.PAYMENT_PLAN not in path
    assert SaleLotState.IN_PAYMENT not in path


def test_full_cash_next_states():
    assert next_state_for_path(SaleLotState.RESERVATION, PAYMENT_PATH_FULL_CASH) == SaleLotState.PAID_OFF
    assert next_state_for_path(SaleLotState.PAID_OFF, PAYMENT_PATH_FULL_CASH) == SaleLotState.CONTRACT_SIGNED
    assert next_state_for_path(SaleLotState.CONTRACT_SIGNED, PAYMENT_PATH_FULL_CASH) == SaleLotState.LOT_DELIVERED


@pytest.mark.asyncio
async def test_full_cash_reservation_to_paid_off():
    suffix = uuid.uuid4().hex[:8]
    async with AsyncSessionLocal() as session:
        from tests.test_finance_module import _advance_to_reservation, _ensure_cash, _new_lead

        user_id, instance_id, lot_id = await _new_lead(session, suffix)
        await _ensure_cash(session, user_id)
        await _advance_to_reservation(session, instance_id, lot_id, user_id)
        inst = await _repo.get_by_id(session, instance_id)
        lot_row = await session.get(Lot, lot_id)
        lot_price = Decimal(str(lot_row.price))

        result = await SaleWorkflowEngine.advance(
            session,
            instance_id,
            WorkflowAdvanceRequest(
                expected_state=inst.current_state,
                contract=ContractCreate(
                    sale_modality='cash',
                    down_payment=lot_price,
                    installment_count=1,
                ),
                payment=PaymentRegister(amount_paid=lot_price, payment_method='numerario'),
            ),
            user_id=user_id,
            user_permissions=ADMIN_PERMS,
        )
        await session.commit()

        assert result.advanced is True
        assert result.workflow.current_state == SaleLotState.PAID_OFF
        assert 'full_payment_settled' in result.operations

        contract = await SaleFinanceHelper.get_contract_by_workflow(session, instance_id)
        assert contract is not None
        assert SaleFinanceHelper.is_fully_paid(contract)
        inst = await _repo.get_by_id(session, instance_id)
        assert resolve_payment_path(inst, contract) == PAYMENT_PATH_FULL_CASH


@pytest.mark.asyncio
async def test_full_cash_cannot_generate_payment_plan():
    suffix = uuid.uuid4().hex[:8]
    async with AsyncSessionLocal() as session:
        from tests.test_finance_module import _advance_to_reservation, _ensure_cash, _new_lead

        user_id, instance_id, lot_id = await _new_lead(session, suffix)
        await _ensure_cash(session, user_id)
        await _advance_to_reservation(session, instance_id, lot_id, user_id)
        inst = await _repo.get_by_id(session, instance_id)
        lot_row = await session.get(Lot, lot_id)
        lot_price = Decimal(str(lot_row.price))

        await SaleWorkflowEngine.advance(
            session,
            instance_id,
            WorkflowAdvanceRequest(
                expected_state=inst.current_state,
                contract=ContractCreate(
                    sale_modality='cash',
                    down_payment=lot_price,
                    installment_count=1,
                ),
                payment=PaymentRegister(amount_paid=lot_price, payment_method='numerario'),
            ),
            user_id=user_id,
            user_permissions=ADMIN_PERMS,
        )
        await session.commit()

        inst = await _repo.get_by_id(session, instance_id)
        assert inst.current_state == SaleLotState.PAID_OFF

        result = await SaleWorkflowEngine.advance(
            session,
            instance_id,
            WorkflowAdvanceRequest(expected_state=inst.current_state),
            user_id=user_id,
            user_permissions=ADMIN_PERMS,
        )
        await session.commit()

        assert result.workflow.current_state == SaleLotState.CONTRACT_SIGNED
        contract = await SaleFinanceHelper.get_contract_by_workflow(session, instance_id)
        active_payments = [p for p in contract.payments if p.deleted_at is None]
        assert len(active_payments) == 1
        assert contract.sale_modality == 'cash'


@pytest.mark.asyncio
async def test_partial_path_still_requires_entrada():
    suffix = uuid.uuid4().hex[:8]
    async with AsyncSessionLocal() as session:
        from tests.test_finance_module import _advance_to_reservation, _ensure_cash, _new_lead

        user_id, instance_id, lot_id = await _new_lead(session, suffix)
        await _ensure_cash(session, user_id)
        await _advance_to_reservation(session, instance_id, lot_id, user_id)
        inst = await _repo.get_by_id(session, instance_id)

        with pytest.raises(Exception) as exc:
            await SaleWorkflowEngine.advance(
                session,
                instance_id,
                WorkflowAdvanceRequest(expected_state=inst.current_state),
                user_id=user_id,
                user_permissions=ADMIN_PERMS,
            )
        assert 'entrada' in str(exc.value).lower()
