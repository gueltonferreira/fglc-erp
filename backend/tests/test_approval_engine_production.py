"""Testes de produção: tokens, optimistic lock, idempotência, reassign."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

_BACKEND_DIR = Path(__file__).resolve().parents[1]


def _login(client: TestClient, email: str, password: str) -> str:
    response = client.post('/api/v1/auth/login', json={'email': email, 'password': password})
    assert response.status_code == 200, response.text
    return response.json()['access_token']


def _auth(token: str) -> dict[str, str]:
    return {'Authorization': f'Bearer {token}'}


@pytest.fixture
def admin_token(client: TestClient) -> str:
    return _login(client, 'admin@fglc.com', 'Admin@123')


@pytest.fixture
def gerente_token(client: TestClient) -> str:
    return _login(client, 'gerente@fglc.com', 'Gerente@123')


@pytest.fixture
def caixa_token(client: TestClient) -> str:
    return _login(client, 'caixa@fglc.com', 'Caixa@123')


@pytest.fixture(scope='module', autouse=True)
def ensure_rbac():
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
    subprocess.run([sys.executable, '-c', script], cwd=_BACKEND_DIR, check=True, capture_output=True)


def _submit_with_key(email: str, idempotency_key: str | None = None) -> dict:
    key_repr = repr(idempotency_key)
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
            entity='payment',
            action='reverse',
            subject_type='payment',
            subject_id=uuid4(),
            payload={{'reason': 'prod hardening'}},
            metadata={{'channel': 'test'}},
            requested_by=user,
            idempotency_key={key_repr},
        )
        if result.status != GatewayStatus.PENDING:
            raise SystemExit(f'Expected PENDING got {{result.status}}: {{result.message}}')
        await db.commit()
        print(f'{{result.request_id}}|{{result.approval_token}}|{{result.lock_version}}|{{result.entity}}|{{result.action}}')

asyncio.run(main())
"""
    proc = subprocess.run(
        [sys.executable, '-c', script],
        cwd=_BACKEND_DIR,
        check=True,
        capture_output=True,
        text=True,
    )
    line = proc.stdout.strip().splitlines()[-1]
    req_id, token, lock_version, entity, action = line.split('|')
    return {
        'request_id': req_id,
        'approval_token': token if token != 'None' else None,
        'lock_version': int(lock_version),
        'entity': entity,
        'action': action,
    }


def test_request_has_entity_action_metadata(client: TestClient, gerente_token: str):
    created = _submit_with_key('caixa@fglc.com')
    assert created['entity'] == 'payment'
    assert created['action'] == 'reverse'
    detail = client.get(
        f"/api/v1/approvals/requests/{created['request_id']}",
        headers=_auth(gerente_token),
    )
    assert detail.status_code == 200, detail.text
    body = detail.json()
    assert body['entity'] == 'payment'
    assert body['action'] == 'reverse'
    assert body['operation_code'] == 'payment.reverse'
    assert body['request_metadata'] == {'channel': 'test'}
    assert body['lock_version'] >= 1
    assert body['approval_token']


def test_idempotent_submit_returns_same_request():
    key = f'idem-{uuid4().hex}'
    first = _submit_with_key('caixa@fglc.com', idempotency_key=key)
    second = _submit_with_key('caixa@fglc.com', idempotency_key=key)
    assert first['request_id'] == second['request_id']


def test_optimistic_lock_conflict(client: TestClient, gerente_token: str):
    created = _submit_with_key('caixa@fglc.com')
    bad = client.post(
        f"/api/v1/approvals/requests/{created['request_id']}/decide",
        headers=_auth(gerente_token),
        json={'action': 'approve', 'expected_version': 99999},
    )
    assert bad.status_code == 409, bad.text

    ok = client.post(
        f"/api/v1/approvals/requests/{created['request_id']}/decide",
        headers=_auth(gerente_token),
        json={
            'action': 'approve',
            'expected_version': created['lock_version'],
            'comment': 'lock ok',
        },
    )
    assert ok.status_code == 200, ok.text
    assert ok.json()['lock_version'] > created['lock_version']


def test_decide_by_token(client: TestClient, gerente_token: str):
    created = _submit_with_key('caixa@fglc.com')
    assert created['approval_token']
    # Token decide without Authorization header
    decided = client.post(
        '/api/v1/approvals/token/decide',
        json={'token': created['approval_token'], 'action': 'approve', 'comment': 'via token'},
    )
    assert decided.status_code == 200, decided.text
    assert decided.json()['status'] in {'approved', 'executed'}

    # Confirm via authenticated detail
    detail = client.get(
        f"/api/v1/approvals/requests/{created['request_id']}",
        headers=_auth(gerente_token),
    )
    assert detail.status_code == 200
    assert any(d['action'] == 'approve' for d in detail.json()['decisions'])


def test_manual_reassign(client: TestClient, admin_token: str, gerente_token: str):
    created = _submit_with_key('caixa@fglc.com')
    reassigned = client.post(
        f"/api/v1/approvals/requests/{created['request_id']}/reassign",
        headers=_auth(admin_token),
        json={'resolver_type': 'role', 'resolver_value': 'administrador'},
    )
    assert reassigned.status_code == 200, reassigned.text
    body = reassigned.json()
    assert body['lock_version'] > created['lock_version']
    pending = [s for s in body['steps'] if s['status'] == 'pending']
    assert pending
    assert pending[0]['resolver_value'] == 'administrador'
    assert pending[0]['reassignment_count'] >= 1

    # Admin can now approve
    decide = client.post(
        f"/api/v1/approvals/requests/{created['request_id']}/decide",
        headers=_auth(admin_token),
        json={'action': 'approve', 'expected_version': body['lock_version']},
    )
    assert decide.status_code == 200, decide.text
