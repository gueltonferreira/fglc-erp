"""Testes de integração HTTP do Approval Engine."""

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


def _inbox_contains_request(client: TestClient, token: str, request_id: str) -> bool:
    """Pagina a inbox — necessário quando há muitos pedidos pendentes (limite 50/200)."""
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


# ── Gateway submit via subprocess (evita conflito TestClient + AsyncSession) ─


def _gateway_submit_subprocess(
    *,
    email: str = 'caixa@fglc.com',
    operation_code: str = OperationCode.PAYMENT_REVERSE,
) -> str:
    op_literal = str(operation_code)
    script = f"""
import asyncio
from uuid import uuid4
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
            subject_type='payment',
            subject_id=uuid4(),
            payload={{'reason': 'integration test'}},
            requested_by=user,
        )
        if result.status != GatewayStatus.PENDING:
            raise SystemExit(f'Expected PENDING, got {{result.status}}: {{result.message}}')
        if result.request_id is None:
            raise SystemExit('Missing request_id')
        await db.commit()
        print('REQUEST_ID=' + str(result.request_id))

asyncio.run(main())
"""
    proc = subprocess.run(
        [sys.executable, '-c', script],
        cwd=_BACKEND_DIR,
        check=True,
        capture_output=True,
        text=True,
    )
    for line in proc.stdout.splitlines():
        if line.startswith('REQUEST_ID='):
            return line.split('=', 1)[1].strip()
    raise AssertionError(f'Request ID not found in subprocess output: {proc.stdout[-500:]}')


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


# ── 1. Catalog seed ──────────────────────────────────────────────────────────


def test_catalog_operations_includes_payment_reverse(client: TestClient, admin_token: str):
    response = client.get('/api/v1/approvals/operations', headers=_auth_headers(admin_token))
    assert response.status_code == 200, response.text
    codes = {item['code'] for item in response.json()}
    assert OperationCode.PAYMENT_REVERSE in codes
    assert OperationCode.RECEIPT_CANCEL in codes
    assert OperationCode.DISCOUNT_APPLY in codes


# ── 2. Gateway PENDING (service layer via subprocess) ──────────────────────────


def test_gateway_payment_reverse_returns_pending_for_caixa():
    request_id = _gateway_submit_subprocess()
    assert request_id


# ── 3. Sequential approval ───────────────────────────────────────────────────


def test_sequential_approval_gerente_approves_to_approved(
    client: TestClient,
    gerente_token: str,
):
    request_id = _gateway_submit_subprocess()
    decide = client.post(
        f'/api/v1/approvals/requests/{request_id}/decide',
        headers=_auth_headers(gerente_token),
        json={'action': 'approve', 'comment': 'OK gerente'},
    )
    assert decide.status_code == 200, decide.text
    body = decide.json()
    assert body['status'] in {ApprovalStatus.APPROVED, ApprovalStatus.EXECUTED}
    detail = client.get(
        f'/api/v1/approvals/requests/{request_id}',
        headers=_auth_headers(gerente_token),
    )
    assert detail.status_code == 200, detail.text
    assert any(d['action'] == 'approve' for d in detail.json()['decisions'])


# ── 4. Self-approve ban ──────────────────────────────────────────────────────


def test_requester_cannot_approve_own_request(client: TestClient, gerente_token: str):
    # Gerente tem approvals.decide — o bloqueio deve ser auto-aprovação, não RBAC
    request_id = _gateway_submit_subprocess(email='gerente@fglc.com')
    decide = client.post(
        f'/api/v1/approvals/requests/{request_id}/decide',
        headers=_auth_headers(gerente_token),
        json={'action': 'approve'},
    )
    assert decide.status_code == 403
    assert 'auto-aprovação' in decide.json()['detail'].lower()


# ── 5. Parallel mode ─────────────────────────────────────────────────────────


def test_parallel_mode_requires_both_role_approvals(
    client: TestClient,
    admin_token: str,
    gerente_token: str,
):
    suffix = uuid4().hex[:8]
    op_code = _create_operation(client, admin_token, suffix)
    policy_code = f'test_parallel_{suffix}'
    _deactivate_default_policies(client, admin_token, op_code)
    _create_policy(
        client,
        admin_token,
        code=policy_code,
        operation_code=op_code,
        mode=ApprovalMode.PARALLEL,
        priority=1,
        steps=[
            {
                'step_order': 1,
                'name': 'Gerente',
                'resolver_type': ResolverType.ROLE,
                'resolver_value': 'gerente',
                'required_approvals': 1,
            },
            {
                'step_order': 2,
                'name': 'Administrador',
                'resolver_type': ResolverType.ROLE,
                'resolver_value': 'administrador',
                'required_approvals': 1,
            },
        ],
    )

    request_id = _gateway_submit_subprocess(operation_code=op_code)

    first = client.post(
        f'/api/v1/approvals/requests/{request_id}/decide',
        headers=_auth_headers(gerente_token),
        json={'action': 'approve'},
    )
    assert first.status_code == 200, first.text
    assert first.json()['status'] == ApprovalStatus.PENDING

    second = client.post(
        f'/api/v1/approvals/requests/{request_id}/decide',
        headers=_auth_headers(admin_token),
        json={'action': 'approve'},
    )
    assert second.status_code == 200, second.text
    assert second.json()['status'] in {ApprovalStatus.APPROVED, ApprovalStatus.EXECUTED}


# ── 6. Delegation ────────────────────────────────────────────────────────────


def test_delegation_allows_delegate_in_inbox_and_decide(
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
            'reason': 'Teste delegação gerente → admin',
        },
    )
    assert delegation.status_code == 201, delegation.text

    request_id = _gateway_submit_subprocess()

    assert _inbox_contains_request(client, admin_token, str(request_id))

    decide = client.post(
        f'/api/v1/approvals/requests/{request_id}/decide',
        headers=_auth_headers(admin_token),
        json={'action': 'approve', 'comment': 'Delegado'},
    )
    assert decide.status_code == 200, decide.text
    assert decide.json()['status'] in {ApprovalStatus.APPROVED, ApprovalStatus.EXECUTED}

    client.delete(
        f"/api/v1/approvals/delegations/{delegation.json()['id']}",
        headers=_auth_headers(admin_token),
    )


# ── 7. SLA process endpoint ──────────────────────────────────────────────────


def test_process_sla_endpoint_returns_ok(client: TestClient, admin_token: str):
    response = client.post('/api/v1/approvals/process-sla', headers=_auth_headers(admin_token))
    assert response.status_code == 200, response.text
    body = response.json()
    assert 'escalated' in body
    assert 'message' in body
    assert isinstance(body['escalated'], int)


# ── 8. RBAC inbox ────────────────────────────────────────────────────────────


def test_rbac_comercial_without_approvals_view_gets_403_on_inbox(
    client: TestClient,
    admin_token: str,
):
    suffix = uuid4().hex[:6]
    role_code = f'no_approvals_{suffix}'
    create_role = client.post(
        '/api/v1/roles',
        headers=_auth_headers(admin_token),
        json={
            'code': role_code,
            'name': f'Sem Aprovações {suffix}',
            'description': 'Role de teste sem approvals.view',
        },
    )
    assert create_role.status_code == 201, create_role.text

    perms = client.put(
        f'/api/v1/roles/{role_code}/permissions',
        headers=_auth_headers(admin_token),
        json={
            'permission_codes': [
                'dashboard.view',
                'clients.view',
            ]
        },
    )
    assert perms.status_code == 200, perms.text

    email = f'no.approvals.{suffix}@fglc.com'
    password = 'NoApprovals1'
    user = client.post(
        '/api/v1/users',
        headers=_auth_headers(admin_token),
        json={
            'email': email,
            'full_name': 'Sem Aprovações',
            'password': password,
            'role_id': create_role.json()['id'],
            'must_change_password': False,
        },
    )
    assert user.status_code == 201, user.text

    token = _login(client, email, password)
    inbox = client.get('/api/v1/approvals/inbox', headers=_auth_headers(token))
    assert inbox.status_code == 403

    client.delete(f"/api/v1/users/{user.json()['id']}", headers=_auth_headers(admin_token))
    client.delete(f'/api/v1/roles/{role_code}', headers=_auth_headers(admin_token))


def test_rbac_gerente_can_view_inbox(client: TestClient, gerente_token: str):
    response = client.get('/api/v1/approvals/inbox', headers=_auth_headers(gerente_token))
    assert response.status_code == 200, response.text
    assert 'items' in response.json()
    assert 'total' in response.json()


# ── 9. Reject flow ───────────────────────────────────────────────────────────


def test_reject_flow_sets_rejected_and_does_not_execute(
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
        code=f'test_reject_{suffix}',
        operation_code=op_code,
        priority=1,
        auto_execute=True,
        steps=[
            {
                'step_order': 1,
                'name': 'Gerente',
                'resolver_type': ResolverType.ROLE,
                'resolver_value': 'gerente',
            }
        ],
    )

    request_id = _gateway_submit_subprocess(operation_code=op_code)
    reject = client.post(
        f'/api/v1/approvals/requests/{request_id}/decide',
        headers=_auth_headers(gerente_token),
        json={'action': 'reject', 'comment': 'Não autorizado'},
    )
    assert reject.status_code == 200, reject.text
    body = reject.json()
    assert body['status'] == ApprovalStatus.REJECTED
    assert body['execution'] is None


# ── 10. Policy admin CRUD ────────────────────────────────────────────────────


def test_policy_admin_create_and_list(client: TestClient, admin_token: str):
    suffix = uuid4().hex[:8]
    op_code = _create_operation(client, admin_token, suffix)
    policy_code = f'test_crud_{suffix}'

    created = _create_policy(
        client,
        admin_token,
        code=policy_code,
        operation_code=op_code,
        priority=50,
        steps=[
            {
                'step_order': 1,
                'name': 'Gerente',
                'resolver_type': ResolverType.ROLE,
                'resolver_value': 'gerente',
            }
        ],
    )
    assert created['code'] == policy_code
    assert created['operation_code'] == op_code
    assert len(created['steps']) == 1

    listed = client.get('/api/v1/approvals/policies', headers=_auth_headers(admin_token))
    assert listed.status_code == 200, listed.text
    codes = {p['code'] for p in listed.json()}
    assert policy_code in codes
