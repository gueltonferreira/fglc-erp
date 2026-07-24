from datetime import date
from decimal import Decimal
from types import SimpleNamespace
from uuid import uuid4

import pytest

from app.core.permissions import RoleCode
from app.modules.sales.services.deal_price_service import DealPriceService
from app.modules.workflow.definitions.sale_lot_states import SaleLotState
from app.modules.workflow.domain.exceptions import WorkflowRuleViolationError


def _user(*, role: str, is_superuser: bool = False):
    return SimpleNamespace(
        id=uuid4(),
        email=f'{role}@test.local',
        is_superuser=is_superuser,
        role=SimpleNamespace(code=role),
    )


def _contract(*, total='250.00', down='50.00', modality='installment', status='draft', payments=None):
    return SimpleNamespace(
        id=uuid4(),
        status=status,
        deleted_at=None,
        sale_modality=modality,
        total_amount=Decimal(total),
        down_payment=Decimal(down),
        installment_count=4,
        contract_date=date(2026, 7, 1),
        lot_id=uuid4(),
        workflow_instance_id=uuid4(),
        payments=payments
        or [
            SimpleNamespace(
                id=uuid4(),
                deleted_at=None,
                status='pending',
                amount_paid=Decimal('0'),
                installment_number=None,
            )
        ],
    )


@pytest.mark.asyncio
async def test_comercial_allowed_in_reservation(monkeypatch):
    contract = _contract()
    user = _user(role=RoleCode.COMERCIAL)

    async def fake_receipt(_db, _c):
        return False

    class FakeDb:
        async def get(self, _model, _id):
            return SimpleNamespace(current_state=SaleLotState.RESERVATION)

    monkeypatch.setattr(DealPriceService, 'has_issued_receipt', fake_receipt)
    wf = await DealPriceService.assert_editable(FakeDb(), contract, user=user, role_code=RoleCode.COMERCIAL)
    assert wf.current_state == SaleLotState.RESERVATION


@pytest.mark.asyncio
async def test_comercial_blocked_after_reservation(monkeypatch):
    contract = _contract()
    user = _user(role=RoleCode.COMERCIAL)

    async def fake_receipt(_db, _c):
        return False

    class FakeDb:
        async def get(self, _model, _id):
            return SimpleNamespace(current_state=SaleLotState.ENTRADA_RECEBIDA)

    monkeypatch.setattr(DealPriceService, 'has_issued_receipt', fake_receipt)
    with pytest.raises(WorkflowRuleViolationError, match='até à fase de Reserva'):
        await DealPriceService.assert_editable(
            FakeDb(), contract, user=user, role_code=RoleCode.COMERCIAL
        )


@pytest.mark.asyncio
async def test_admin_blocked_after_payment(monkeypatch):
    contract = _contract(
        payments=[
            SimpleNamespace(
                id=uuid4(),
                deleted_at=None,
                status='paid',
                amount_paid=Decimal('50'),
                installment_number=None,
            )
        ]
    )
    user = _user(role=RoleCode.ADMINISTRADOR)

    async def fake_receipt(_db, _c):
        return False

    class FakeDb:
        async def get(self, _model, _id):
            return SimpleNamespace(current_state=SaleLotState.IN_PAYMENT)

    monkeypatch.setattr(DealPriceService, 'has_issued_receipt', fake_receipt)
    with pytest.raises(WorkflowRuleViolationError, match='primeiro pagamento|Renegociação'):
        await DealPriceService.assert_editable(
            FakeDb(), contract, user=user, role_code=RoleCode.ADMINISTRADOR
        )


@pytest.mark.asyncio
async def test_gerente_allowed_before_payment(monkeypatch):
    contract = _contract()
    user = _user(role=RoleCode.GERENTE)

    async def fake_receipt(_db, _c):
        return False

    class FakeDb:
        async def get(self, _model, _id):
            return SimpleNamespace(current_state=SaleLotState.CONTRACT_SIGNED)

    monkeypatch.setattr(DealPriceService, 'has_issued_receipt', fake_receipt)
    wf = await DealPriceService.assert_editable(
        FakeDb(), contract, user=user, role_code=RoleCode.GERENTE
    )
    assert wf.current_state == SaleLotState.CONTRACT_SIGNED


def test_significant_deviation_from_lot():
    assert DealPriceService.significant_deviation_from_lot(Decimal('100000'), Decimal('250'))
    assert DealPriceService.significant_deviation_from_lot(Decimal('100000'), Decimal('130000'))
    assert not DealPriceService.significant_deviation_from_lot(Decimal('100000'), Decimal('110000'))
    assert not DealPriceService.significant_deviation_from_lot(None, Decimal('250'))


def test_write_deal_price_creates_full_audit_entry(monkeypatch):
    monkeypatch.setattr(
        'app.modules.sales.services.deal_price_service.flag_modified',
        lambda *_a, **_k: None,
    )
    workflow = SimpleNamespace(
        id=uuid4(),
        current_state=SaleLotState.RESERVATION,
        context_json={},
    )
    user = _user(role=RoleCode.COMERCIAL)
    contract_id = uuid4()
    entry = DealPriceService.write_deal_price_to_workflow(
        workflow,
        amount=Decimal('250000'),
        down_payment=Decimal('50000'),
        reason='Correcção de milhares',
        user=user,
        role_code=RoleCode.COMERCIAL,
        contract_id=contract_id,
        previous_amount=Decimal('250'),
        previous_down_payment=Decimal('50'),
        administrative=True,
    )
    assert entry['version'] == 1
    assert entry['previous_amount'] == '250.00'
    assert entry['new_amount'] == '250000.00'
    assert entry['user_email'] == user.email
    assert entry['role'] == RoleCode.COMERCIAL
    assert entry['reason'] == 'Correcção de milhares'
    assert entry['workflow_step'] == SaleLotState.RESERVATION
    assert entry['workflow_instance_id'] == str(workflow.id)
    assert entry['contract_id'] == str(contract_id)
    assert entry['changed_at']
    assert workflow.context_json['deal_price']['amount'] == '250000.00'
    assert workflow.context_json['deal_price']['version'] == 1
    assert workflow.context_json['has_administrative_price_change'] is True
    assert DealPriceService.has_administrative_price_change(workflow)


def test_second_write_increments_version(monkeypatch):
    monkeypatch.setattr(
        'app.modules.sales.services.deal_price_service.flag_modified',
        lambda *_a, **_k: None,
    )
    workflow = SimpleNamespace(
        id=uuid4(),
        current_state=SaleLotState.RESERVATION,
        context_json={},
    )
    user = _user(role=RoleCode.GERENTE)
    DealPriceService.write_deal_price_to_workflow(
        workflow,
        amount=Decimal('100000'),
        down_payment=Decimal('20000'),
        reason='Inicial',
        user=user,
        role_code=RoleCode.GERENTE,
        contract_id=None,
        previous_amount=None,
        previous_down_payment=None,
        administrative=False,
    )
    entry2 = DealPriceService.write_deal_price_to_workflow(
        workflow,
        amount=Decimal('120000'),
        down_payment=Decimal('24000'),
        reason='Ajuste',
        user=user,
        role_code=RoleCode.GERENTE,
        contract_id=None,
        previous_amount=Decimal('100000'),
        previous_down_payment=Decimal('20000'),
        administrative=True,
    )
    assert entry2['version'] == 2
    assert DealPriceService.get_price_version(workflow) == 2
    assert len(DealPriceService.get_price_history(workflow)) == 2
