"""Testes end-to-end do Approval Engine — fluxos de negócio completos."""

from __future__ import annotations

import subprocess
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from app.modules.approvals.constants import (
    ApprovalMode,
    ApprovalStatus,
    GatewayStatus,
    OperationCode,
    ResolverType,
)

_BACKEND_DIR = Path(__file__).resolve().parents[1]


# ── Auth helpers ─────────────────────────────────────────────────────────────


def _login(client: TestClient, email: str, password: str) -> str:
    response = client.post('/api/v1/auth/login', json={'email': email, 'password': password})
    assert response.status_code == 200, response.text
    return response.json()['access_token']


def _auth_headers(token: str) -> dict[str, str]:
    return {'Authorization': f'Bearer {token}'}


@pytest.fixture
def admin_token(client: TestClient) -> str:
    return _login(client, 'admin@fglc.com', 'Admin@123')


@pytest.fixture
def gerente_token(client: TestClient) -> str:
    return _login(client, 'gerente@fglc.com', 'Gerente@123')


@pytest.fixture
def comercial_token(client: TestClient) -> str:
    return _login(client, 'comercial@fglc.com', 'Comercial@123')


@pytest.fixture
def caixa_token(client: TestClient) -> str:
    return _login(client, 'caixa@fglc.com', 'Caixa@123')


@pytest.fixture(scope='module', autouse=True)
def ensure_approval_rbac_synced():
    """Sincroniza RBAC num subprocesso para evitar conflitos de event loop."""
    script = """
import asyncio
from app.core.database import AsyncSessionLocal
from app.core.rbac_sync import sync_rbac_catalog_async

async def main():
    async with AsyncSessionLocal() as db:
        await sync_rbac_catalog_async(db)
        await db.commit()

asyncio.run(main())
"""
    subprocess.run(
        [sys.executable, '-c', script],
        cwd=_BACKEND_DIR,
        check=True,
        capture_output=True,
    )


def _me(client: TestClient, token: str) -> dict:
    response = client.get('/api/v1/auth/me', headers=_auth_headers(token))
    assert response.status_code == 200, response.text
    return response.json()


# ── Policy / operation helpers ────────────────────────────────────────────────


def _create_operation(client: TestClient, admin_token: str, suffix: str) -> str:
    op_code = f'test.op.{suffix}'
    response = client.post(
        '/api/v1/approvals/operations',
        headers=_auth_headers(admin_token),
        json={
            'code': op_code,
            'name': f'Test operation {suffix}',
            'module': 'tests',
            'description': 'Operação de teste automatizado',
            'is_active': True,
        },
    )
    assert response.status_code == 201, response.text
    return op_code


def _ensure_operation(
    client: TestClient,
    admin_token: str,
    *,
    code: str,
    name: str,
    module: str = 'tests',
) -> None:
    response = client.post(
        '/api/v1/approvals/operations',
        headers=_auth_headers(admin_token),
        json={
            'code': code,
            'name': name,
            'module': module,
            'description': 'Operação E2E',
            'is_active': True,
        },
    )
    if response.status_code == 409:
        return
    assert response.status_code == 201, response.text


def _create_policy(
    client: TestClient,
    admin_token: str,
    *,
    code: str,
    operation_code: str,
    mode: str = 'sequential',
    steps: list[dict],
    priority: int = 5,
    conditions: dict | None = None,
    auto_execute: bool = False,
) -> dict:
    response = client.post(
        '/api/v1/approvals/policies',
        headers=_auth_headers(admin_token),
        json={
            'code': code,
            'name': f'Policy {code}',
            'operation_code': operation_code,
            'mode': mode,
            'is_active': True,
            'priority': priority,
            'conditions': conditions,
            'auto_execute': auto_execute,
            'sla_minutes': 60,
            'steps': steps,
        },
    )
    assert response.status_code == 201, response.text
    return response.json()


def _deactivate_default_policies(client: TestClient, admin_token: str, operation_code: str) -> None:
    policies = client.get('/api/v1/approvals/policies', headers=_auth_headers(admin_token))
    assert policies.status_code == 200, policies.text
    for policy in policies.json():
        if policy['operation_code'] == operation_code and policy['is_active']:
            if policy['code'].startswith('default_'):
                client.patch(
                    f"/api/v1/approvals/policies/{policy['id']}",
                    headers=_auth_headers(admin_token),
                    json={'is_active': False},
                )


def _gerente_step(step_order: int = 1) -> dict:
    return {
        'step_order': step_order,
        'name': 'Gerente',
        'resolver_type': ResolverType.ROLE,
        'resolver_value': 'gerente',
        'required_approvals': 1,
    }


def _admin_step(step_order: int = 2) -> dict:
    return {
        'step_order': step_order,
        'name': 'Administrador',
        'resolver_type': ResolverType.ROLE,
        'resolver_value': 'administrador',
        'required_approvals': 1,
    }


# ── Gateway / subprocess helpers ──────────────────────────────────────────────


def _gateway_submit_subprocess(
    *,
    email: str = 'caixa@fglc.com',
    operation_code: str = OperationCode.PAYMENT_REVERSE,
    subject_type: str = 'payment',
    subject_id: str | None = None,
    payload: dict | None = None,
    context: dict | None = None,
    amount: float | None = None,
    expect_status: str = GatewayStatus.PENDING,
) -> dict[str, str | None]:
    op_literal = str(operation_code)
    expect_literal = str(expect_status)
    subject_expr = f'UUID({subject_id!r})' if subject_id else 'uuid4()'
    payload_literal = repr(payload or {})
    context_literal = repr(context) if context is not None else 'None'
    amount_literal = repr(amount)
    script = f"""
import asyncio
from uuid import UUID, uuid4
from sqlalchemy import select
from app.core.database import AsyncSessionLocal
from app.models.user import User
from app.modules.approvals.constants import GatewayStatus
from app.modules.approvals.services.gateway import ApprovalGateway

async def main():
    async with AsyncSessionLocal() as db:
        user = (await db.execute(
            select(User).where(User.email == {email!r}, User.deleted_at.is_(None))
        )).scalar_one()
        result = await ApprovalGateway.submit(
            db,
            operation_code={op_literal!r},
            subject_type={subject_type!r},
            subject_id={subject_expr},
            payload={payload_literal},
            requested_by=user,
            context={context_literal},
            amount={amount_literal},
        )
        if result.status != {expect_literal!r}:
            raise SystemExit(
                "Expected " + {expect_literal!r} + ", got " + str(result.status) + ": " + str(result.message)
            )
        await db.commit()
        print('STATUS=' + str(result.status))
        print('REQUEST_ID=' + (str(result.request_id) if result.request_id else ''))
        print('MESSAGE=' + (result.message or ''))

asyncio.run(main())
"""
    proc = subprocess.run(
        [sys.executable, '-c', script],
        cwd=_BACKEND_DIR,
        check=True,
        capture_output=True,
        text=True,
    )
    parsed: dict[str, str | None] = {'status': None, 'request_id': None, 'message': None}
    for line in proc.stdout.splitlines():
        if line.startswith('STATUS='):
            parsed['status'] = line.split('=', 1)[1].strip()
        elif line.startswith('REQUEST_ID='):
            value = line.split('=', 1)[1].strip()
            parsed['request_id'] = value or None
        elif line.startswith('MESSAGE='):
            parsed['message'] = line.split('=', 1)[1].strip()
    if parsed['status'] is None:
        raise AssertionError(f'Gateway subprocess output missing STATUS: {proc.stdout[-500:]}')
    return parsed


def _set_sla_past_subprocess(request_id: str) -> None:
    script = f"""
import asyncio
from datetime import UTC, datetime, timedelta
from uuid import UUID
from sqlalchemy import select
from sqlalchemy.orm import selectinload
from app.core.database import AsyncSessionLocal
from app.models.approvals import ApprovalRequest
from app.modules.approvals.constants import StepStatus

async def main():
    async with AsyncSessionLocal() as db:
        request = (await db.execute(
            select(ApprovalRequest)
            .options(selectinload(ApprovalRequest.steps))
            .where(ApprovalRequest.id == UUID({request_id!r}))
        )).scalar_one()
        past = datetime.now(UTC) - timedelta(hours=2)
        request.sla_deadline_at = past
        for step in request.steps:
            if step.status == StepStatus.PENDING:
                step.sla_deadline_at = past
        await db.commit()

asyncio.run(main())
"""
    subprocess.run(
        [sys.executable, '-c', script],
        cwd=_BACKEND_DIR,
        check=True,
        capture_output=True,
        text=True,
    )


# ── Business data helpers ─────────────────────────────────────────────────────


def _reserve_lot_via_workflow(client: TestClient, token: str, lot_id: str | None = None) -> dict:
    suffix = uuid4().hex[:8]
    candidates: list[dict] = []
    if lot_id:
        lot_resp = client.get(f'/api/v1/lots/{lot_id}', headers=_auth_headers(token))
        assert lot_resp.status_code == 200, lot_resp.text
        candidates = [lot_resp.json()]
    else:
        list_resp = client.get(
            '/api/v1/lots',
            headers=_auth_headers(token),
            params={'status': 'available', 'limit': 50},
        )
        assert list_resp.status_code == 200, list_resp.text
        candidates = list_resp.json()['items']
        assert candidates, 'Nenhum lote disponível para testes E2E'

    last_error = ''
    for lot in candidates:
        response = client.post(
            '/api/v1/workflow/sales/reserve-from-lot',
            headers=_auth_headers(token),
            json={
                'lot_id': lot['id'],
                'full_name': f'E2E Client {suffix}',
                'phone': '+258841000000',
                'email': f'e2e.{suffix}@example.com',
                'notes': 'E2E approval test reservation',
            },
        )
        if response.status_code == 201:
            body = response.json()
            assert body['current_state'] == 'reservation'
            return body
        last_error = response.text

    raise AssertionError(f'Nenhum lote reservável encontrado: {last_error}')


def _find_active_reservation(client: TestClient, token: str, lot_id: str) -> dict:
    response = client.get(
        '/api/v1/reservations',
        headers=_auth_headers(token),
        params={'lot_id': lot_id, 'status': 'active', 'limit': 5},
    )
    assert response.status_code == 200, response.text
    items = response.json()['items']
    assert items, f'Reserva activa não encontrada para lote {lot_id}'
    return items[0]


def _approve_request(
    client: TestClient,
    token: str,
    request_id: str,
    *,
    comment: str = 'Aprovado E2E',
) -> dict:
    response = client.post(
        f'/api/v1/approvals/requests/{request_id}/decide',
        headers=_auth_headers(token),
        json={'action': 'approve', 'comment': comment},
    )
    assert response.status_code == 200, response.text
    return response.json()


def _inbox_contains_request(client: TestClient, token: str, request_id: str) -> bool:
    """Pagina a inbox — necessário quando há muitos pedidos pendentes."""
    skip = 0
    limit = 200
    while True:
        response = client.get(
            '/api/v1/approvals/inbox',
            headers=_auth_headers(token),
            params={'skip': skip, 'limit': limit},
        )
        assert response.status_code == 200, response.text
        body = response.json()
        if request_id in {item['id'] for item in body['items']}:
            return True
        total = body['total']
        skip += limit
        if skip >= total:
            return False


def _audit_actions_for_request(client: TestClient, token: str, request_id: str) -> set[str]:
    response = client.get(
        '/api/v1/audit',
        headers=_auth_headers(token),
        params={'entity_id': request_id, 'limit': 50},
    )
    assert response.status_code == 200, response.text
    return {item['action'] for item in response.json()['items']}


# ── 1. Reserve lot / reservation.create auto ───────────────────────────────────


def test_e2e_reserve_lot_and_reservation_create_auto(
    client: TestClient,
    admin_token: str,
):
    workflow = _reserve_lot_via_workflow(client, admin_token)
    assert workflow['lot_id']

    gateway = _gateway_submit_subprocess(
        email='comercial@fglc.com',
        operation_code=OperationCode.RESERVATION_CREATE,
        subject_type='reservation',
        payload={'notes': 'gateway auto test'},
        expect_status=GatewayStatus.AUTO_EXECUTED,
    )
    assert gateway['request_id'] is None


# ── 2. Cancel reservation (pending → approve) ────────────────────────────────


def test_e2e_cancel_reservation_pending_then_approve(
    client: TestClient,
    admin_token: str,
    gerente_token: str,
):
    workflow = _reserve_lot_via_workflow(client, admin_token)
    reservation = _find_active_reservation(client, admin_token, workflow['lot_id'])

    cancel = client.post(
        f"/api/v1/reservations/{reservation['id']}/cancel",
        headers=_auth_headers(admin_token),
    )
    assert cancel.status_code == 202, cancel.text
    body = cancel.json()
    assert body['approval_status'] == GatewayStatus.PENDING
    request_id = body['request_id']
    assert request_id

    approved = _approve_request(client, gerente_token, request_id)
    assert approved['status'] in {ApprovalStatus.APPROVED, ApprovalStatus.EXECUTED}


# ── 3. Contract create via gateway (AUTO) ────────────────────────────────────


def test_e2e_contract_create_auto_via_gateway(client: TestClient):
    gateway = _gateway_submit_subprocess(
        operation_code=OperationCode.CONTRACT_CREATE,
        subject_type='contract',
        payload={'source': 'e2e-gateway'},
        expect_status=GatewayStatus.AUTO_EXECUTED,
    )
    assert gateway['request_id'] is None


# ── 4. Payment approval (custom payment.register policy) ─────────────────────


def test_e2e_payment_register_policy_pending_then_approve(
    client: TestClient,
    admin_token: str,
    gerente_token: str,
):
    op_code = 'payment.register'
    suffix = uuid4().hex[:8]
    _ensure_operation(
        client,
        admin_token,
        code=op_code,
        name='Registar pagamento',
        module='finance',
    )
    _deactivate_default_policies(client, admin_token, op_code)
    _create_policy(
        client,
        admin_token,
        code=f'e2e_payment_register_{suffix}',
        operation_code=op_code,
        priority=1,
        auto_execute=True,
        steps=[_gerente_step()],
    )

    gateway = _gateway_submit_subprocess(
        operation_code=op_code,
        subject_type='payment',
        payload={'amount_paid': '1000.00', 'payment_method': 'cash'},
        amount=1000.0,
        expect_status=GatewayStatus.PENDING,
    )
    request_id = gateway['request_id']
    assert request_id

    approved = _approve_request(client, gerente_token, request_id)
    assert approved['status'] == ApprovalStatus.APPROVED


# ── 5. Reverse payment (fake UUID → approve → failed execute) ─────────────────


def test_e2e_payment_reverse_fake_uuid_approve_execution_fails(
    client: TestClient,
    gerente_token: str,
):
    fake_id = str(uuid4())
    gateway = _gateway_submit_subprocess(
        operation_code=OperationCode.PAYMENT_REVERSE,
        subject_type='payment',
        subject_id=fake_id,
        payload={'reason': 'E2E estorno inexistente'},
        expect_status=GatewayStatus.PENDING,
    )
    request_id = gateway['request_id']
    assert request_id

    approved = _approve_request(client, gerente_token, request_id)
    assert approved['status'] == ApprovalStatus.APPROVED

    detail = client.get(
        f'/api/v1/approvals/requests/{request_id}',
        headers=_auth_headers(gerente_token),
    )
    assert detail.status_code == 200, detail.text
    body = detail.json()
    assert body['status'] == ApprovalStatus.APPROVED
    if body.get('execution'):
        assert body['execution']['status'] == 'failed'


# ── 6. Discount approval ─────────────────────────────────────────────────────


def test_e2e_discount_apply_pending_then_approve(
    client: TestClient,
    gerente_token: str,
):
    gateway = _gateway_submit_subprocess(
        operation_code=OperationCode.DISCOUNT_APPLY,
        subject_type='contract',
        payload={'discount_pct': 12, 'discount_amount': '5000'},
        context={'discount_pct': 12},
        amount=5000.0,
        expect_status=GatewayStatus.PENDING,
    )
    request_id = gateway['request_id']
    assert request_id

    approved = _approve_request(client, gerente_token, request_id)
    assert approved['status'] in {ApprovalStatus.APPROVED, ApprovalStatus.EXECUTED}


# ── 7. Price change ────────────────────────────────────────────────────────────


def test_e2e_price_change_pending_then_approve(
    client: TestClient,
    admin_token: str,
    gerente_token: str,
):
    suffix = uuid4().hex[:8]
    _deactivate_default_policies(client, admin_token, OperationCode.PRICE_CHANGE)
    _create_policy(
        client,
        admin_token,
        code=f'e2e_price_change_{suffix}',
        operation_code=OperationCode.PRICE_CHANGE,
        priority=1,
        auto_execute=True,
        steps=[_gerente_step()],
    )

    gateway = _gateway_submit_subprocess(
        operation_code=OperationCode.PRICE_CHANGE,
        subject_type='lot',
        payload={'old_price': '100000', 'new_price': '120000'},
        context={'amount': 20000},
        amount=20000.0,
        expect_status=GatewayStatus.PENDING,
    )
    request_id = gateway['request_id']
    assert request_id

    approved = _approve_request(client, gerente_token, request_id)
    assert approved['status'] == ApprovalStatus.APPROVED


# ── 8. Sale cancellation ─────────────────────────────────────────────────────


def test_e2e_sale_cancel_pending_then_approve(
    client: TestClient,
    admin_token: str,
    gerente_token: str,
):
    workflow = _reserve_lot_via_workflow(client, admin_token)

    cancel = client.post(
        f"/api/v1/workflow/sales/{workflow['id']}/transition",
        headers=_auth_headers(admin_token),
        json={'to_state': 'cancelled', 'observations': 'E2E cancelamento'},
    )
    assert cancel.status_code == 202, cancel.text
    body = cancel.json()
    assert body['approval_status'] == GatewayStatus.PENDING
    request_id = body['request_id']
    assert request_id

    approved = _approve_request(client, gerente_token, request_id)
    assert approved['status'] in {ApprovalStatus.APPROVED, ApprovalStatus.EXECUTED}


# ── 9. Delegation ────────────────────────────────────────────────────────────


def test_e2e_delegation_allows_delegate_decide(
    client: TestClient,
    admin_token: str,
):
    gerente = _me(client, _login(client, 'gerente@fglc.com', 'Gerente@123'))
    admin = _me(client, admin_token)

    delegation = client.post(
        '/api/v1/approvals/delegations',
        headers=_auth_headers(admin_token),
        json={
            'from_user_id': gerente['id'],
            'to_user_id': admin['id'],
            'starts_at': (datetime.now(UTC) - timedelta(hours=1)).isoformat(),
            'ends_at': (datetime.now(UTC) + timedelta(days=1)).isoformat(),
            'reason': 'E2E delegação gerente → admin',
        },
    )
    assert delegation.status_code == 201, delegation.text

    gateway = _gateway_submit_subprocess()
    request_id = gateway['request_id']
    assert request_id

    assert _inbox_contains_request(client, admin_token, request_id)

    approved = _approve_request(client, admin_token, request_id, comment='Delegado E2E')
    assert approved['status'] in {ApprovalStatus.APPROVED, ApprovalStatus.EXECUTED}

    client.delete(
        f"/api/v1/approvals/delegations/{delegation.json()['id']}",
        headers=_auth_headers(admin_token),
    )


# ── 10. Escalation / SLA timeout ─────────────────────────────────────────────


def test_e2e_sla_escalation_process_overdue(
    client: TestClient,
    admin_token: str,
):
    gateway = _gateway_submit_subprocess()
    request_id = gateway['request_id']
    assert request_id

    _set_sla_past_subprocess(request_id)

    response = client.post('/api/v1/approvals/process-sla', headers=_auth_headers(admin_token))
    assert response.status_code == 200, response.text
    body = response.json()
    assert body['escalated'] >= 1

    detail = client.get(
        f'/api/v1/approvals/requests/{request_id}',
        headers=_auth_headers(admin_token),
    )
    assert detail.status_code == 200, detail.text
    assert detail.json()['status'] in {ApprovalStatus.ESCALATED, ApprovalStatus.PENDING}


# ── 11. Parallel approval ──────────────────────────────────────────────────────


def test_e2e_parallel_mode_requires_both_approvals(
    client: TestClient,
    admin_token: str,
    gerente_token: str,
):
    suffix = uuid4().hex[:8]
    op_code = _create_operation(client, admin_token, suffix)
    _deactivate_default_policies(client, admin_token, op_code)
    _create_policy(
        client,
        admin_token,
        code=f'e2e_parallel_{suffix}',
        operation_code=op_code,
        mode=ApprovalMode.PARALLEL,
        priority=1,
        steps=[_gerente_step(1), _admin_step(2)],
    )

    gateway = _gateway_submit_subprocess(operation_code=op_code)
    request_id = gateway['request_id']
    assert request_id

    first = _approve_request(client, gerente_token, request_id)
    assert first['status'] == ApprovalStatus.PENDING

    second = _approve_request(client, admin_token, request_id)
    assert second['status'] in {ApprovalStatus.APPROVED, ApprovalStatus.EXECUTED}


# ── 12. Sequential multi-level approval ──────────────────────────────────────


def test_e2e_sequential_multi_level_two_steps(
    client: TestClient,
    admin_token: str,
    gerente_token: str,
):
    suffix = uuid4().hex[:8]
    op_code = _create_operation(client, admin_token, suffix)
    _deactivate_default_policies(client, admin_token, op_code)
    _create_policy(
        client,
        admin_token,
        code=f'e2e_sequential_{suffix}',
        operation_code=op_code,
        mode=ApprovalMode.SEQUENTIAL,
        priority=1,
        steps=[_gerente_step(1), _admin_step(2)],
    )

    gateway = _gateway_submit_subprocess(operation_code=op_code)
    request_id = gateway['request_id']
    assert request_id

    first = _approve_request(client, gerente_token, request_id)
    assert first['status'] == ApprovalStatus.PENDING
    assert first['current_step_order'] == 2

    second = _approve_request(client, admin_token, request_id)
    assert second['status'] in {ApprovalStatus.APPROVED, ApprovalStatus.EXECUTED}


# ── 13. Audit verification ───────────────────────────────────────────────────


def test_e2e_audit_logs_contain_approval_actions(
    client: TestClient,
    admin_token: str,
    gerente_token: str,
):
    gateway = _gateway_submit_subprocess()
    request_id = gateway['request_id']
    assert request_id

    _approve_request(client, gerente_token, request_id)

    actions = _audit_actions_for_request(client, admin_token, request_id)
    assert 'approval.request' in actions
    assert 'approval.approve' in actions
    assert 'approval.approved' in actions


# ── 14. RBAC verification ────────────────────────────────────────────────────


def test_e2e_rbac_comercial_cannot_decide_without_permission(
    client: TestClient,
    admin_token: str,
    comercial_token: str,
):
    gateway = _gateway_submit_subprocess(email='comercial@fglc.com')
    request_id = gateway['request_id']
    assert request_id

    decide = client.post(
        f'/api/v1/approvals/requests/{request_id}/decide',
        headers=_auth_headers(comercial_token),
        json={'action': 'approve'},
    )
    assert decide.status_code == 403

    gerente_token = _login(client, 'gerente@fglc.com', 'Gerente@123')
    approved = _approve_request(client, gerente_token, request_id)
    assert approved['status'] in {ApprovalStatus.APPROVED, ApprovalStatus.EXECUTED}
