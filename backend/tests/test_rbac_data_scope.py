"""RBAC hardening — commercial own-data scope vs company finance/commercial visibility."""

from uuid import uuid4

import pytest
from fastapi.testclient import TestClient


def _login(client: TestClient, email: str, password: str) -> str:
    response = client.post('/api/v1/auth/login', json={'email': email, 'password': password})
    assert response.status_code == 200, response.text
    return response.json()['access_token']


def _headers(token: str) -> dict[str, str]:
    return {'Authorization': f'Bearer {token}'}


def _seed_foreign_via_api(client: TestClient, admin_token: str) -> tuple[str, str | None]:
    """Create another commercial user + client via HTTP. Contract seeded in-process via reserved helper."""
    roles = client.get('/api/v1/roles', headers=_headers(admin_token))
    assert roles.status_code == 200
    comercial_role = next(r for r in roles.json() if r['code'] == 'comercial')
    suffix = uuid4().hex[:6]
    email = f'rbac.other.{suffix}@fglc.com'
    created = client.post(
        '/api/v1/users',
        headers=_headers(admin_token),
        json={
            'email': email,
            'full_name': 'RBAC Other Seller',
            'password': 'OtherPass1',
            'role_id': comercial_role['id'],
            'must_change_password': False,
        },
    )
    assert created.status_code == 201, created.text

    other_token = _login(client, email, 'OtherPass1')
    foreign_client = client.post(
        '/api/v1/clients',
        headers=_headers(other_token),
        json={
            'full_name': f'RBAC Foreign Client {suffix}',
            'email': f'client.{suffix}@example.com',
            'phone': '+258840000099',
        },
    )
    assert foreign_client.status_code == 201, foreign_client.text
    return foreign_client.json()['id'], created.json()['id']


def _seed_foreign_contract_subprocess(seller_user_id: str, client_id: str) -> str:
    """Seed a foreign contract in a child process to avoid TestClient event-loop clashes."""
    import subprocess
    import sys
    from pathlib import Path

    script = Path(__file__).resolve().parents[1] / 'scripts' / '_seed_rbac_foreign_contract.py'
    # Inline one-liner to avoid extra file if script missing
    code = f"""
from datetime import date
from decimal import Decimal
from uuid import UUID, uuid4
import asyncio
from sqlalchemy import select
from app.core.database import AsyncSessionLocal
from app.models.real_estate import Contract, Development, Lot

async def main():
    seller_id = UUID('{seller_user_id}')
    client_id = UUID('{client_id}')
    suffix = uuid4().hex[:8]
    async with AsyncSessionLocal() as session:
        development = Development(code=f'RBX-{{suffix}}', name=f'RBX {{suffix}}', country='Moçambique')
        session.add(development)
        await session.flush()
        lot = Lot(
            development_id=development.id,
            lot_number=f'X{{suffix[:4]}}',
            block='X',
            lot_type='residential',
            area=Decimal('500'),
            price=Decimal('90000'),
            status='sold',
        )
        session.add(lot)
        await session.flush()
        contract = Contract(
            contract_number=f'CTR-RBX-{{suffix}}',
            client_id=client_id,
            lot_id=lot.id,
            seller_id=seller_id,
            sale_modality='installment',
            contract_date=date.today(),
            total_amount=Decimal('90000'),
            down_payment=Decimal('0'),
            installment_count=9,
            status='active',
        )
        session.add(contract)
        await session.commit()
        print(contract.id)

asyncio.run(main())
"""
    result = subprocess.run(
        [sys.executable, '-c', code],
        cwd=str(Path(__file__).resolve().parents[1]),
        env={**dict(**__import__('os').environ), 'PYTHONPATH': str(Path(__file__).resolve().parents[1])},
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stderr
    return result.stdout.strip().splitlines()[-1]


@pytest.fixture
def admin_token(client: TestClient) -> str:
    return _login(client, 'admin@fglc.com', 'Admin@123')


@pytest.fixture
def comercial_token(client: TestClient) -> str:
    return _login(client, 'comercial@fglc.com', 'Comercial@123')


@pytest.fixture
def finance_viewer_token(client: TestClient) -> str:
    """Caixa has company finance visibility (no financeiro seed user by default)."""
    return _login(client, 'caixa@fglc.com', 'Caixa@123')


def test_commercial_cannot_access_company_finance_dashboard(
    client: TestClient, comercial_token: str, finance_viewer_token: str, admin_token: str
):
    denied = client.get('/api/v1/finance/dashboard', headers=_headers(comercial_token))
    assert denied.status_code == 403, denied.text

    finance = client.get('/api/v1/finance/dashboard', headers=_headers(finance_viewer_token))
    assert finance.status_code == 200, finance.text
    assert 'total_received' in finance.json()

    admin = client.get('/api/v1/finance/dashboard', headers=_headers(admin_token))
    assert admin.status_code == 200


def test_commercial_dashboard_only_returns_personal_kpis(
    client: TestClient, comercial_token: str, admin_token: str
):
    commercial = client.get('/api/v1/dashboard/stats', headers=_headers(comercial_token))
    assert commercial.status_code == 200, commercial.text
    body = commercial.json()
    assert body['scope'] == 'own'
    assert body['users_count'] == 0

    admin = client.get('/api/v1/dashboard/stats', headers=_headers(admin_token))
    assert admin.status_code == 200
    assert admin.json()['scope'] == 'company'


def test_director_still_sees_commercial_company_totals(client: TestClient):
    response = client.post(
        '/api/v1/auth/login',
        json={'email': 'gerente@fglc.com', 'password': 'Gerente@123'},
    )
    assert response.status_code == 200, response.text
    token = response.json()['access_token']
    stats = client.get('/api/v1/dashboard/stats', headers=_headers(token))
    assert stats.status_code == 200
    assert stats.json()['scope'] == 'company'


def test_finance_still_sees_finance_totals(client: TestClient, finance_viewer_token: str):
    response = client.get('/api/v1/finance/dashboard', headers=_headers(finance_viewer_token))
    assert response.status_code == 200
    body = response.json()
    assert 'total_contracted' in body
    assert 'total_received' in body
    assert 'total_outstanding' in body


def test_administrator_still_sees_everything(client: TestClient, admin_token: str):
    dashboard = client.get('/api/v1/dashboard/stats', headers=_headers(admin_token))
    assert dashboard.status_code == 200
    assert dashboard.json()['scope'] == 'company'

    finance = client.get('/api/v1/finance/dashboard', headers=_headers(admin_token))
    assert finance.status_code == 200

    clients = client.get('/api/v1/clients', headers=_headers(admin_token))
    assert clients.status_code == 200


def test_commercial_cannot_read_another_commercial_client(
    client: TestClient, comercial_token: str, admin_token: str
):
    client_id, _seller_id = _seed_foreign_via_api(client, admin_token)

    clients = client.get('/api/v1/clients', headers=_headers(comercial_token), params={'limit': 200})
    assert clients.status_code == 200
    ids = {item['id'] for item in clients.json()['items']}
    assert client_id not in ids

    detail = client.get(f'/api/v1/clients/{client_id}', headers=_headers(comercial_token))
    assert detail.status_code == 403


def test_commercial_cannot_read_another_commercial_contract(
    client: TestClient, comercial_token: str, admin_token: str
):
    client_id, seller_id = _seed_foreign_via_api(client, admin_token)
    contract_id = _seed_foreign_contract_subprocess(seller_id, client_id)

    contracts = client.get('/api/v1/contracts', headers=_headers(comercial_token), params={'limit': 200})
    assert contracts.status_code == 200
    ids = {item['id'] for item in contracts.json()['items']}
    assert contract_id not in ids

    detail = client.get(f'/api/v1/contracts/{contract_id}', headers=_headers(comercial_token))
    assert detail.status_code == 403
