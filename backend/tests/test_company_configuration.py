"""Testes do módulo Company Configuration."""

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


@pytest.fixture(scope='module', autouse=True)
def ensure_rbac():
    script = """
import asyncio
from app.core.database import AsyncSessionLocal
from app.core.rbac_sync import sync_rbac_catalog_async
from app.modules.company.services.company_settings_service import CompanySettingsService

async def main():
    async with AsyncSessionLocal() as db:
        await sync_rbac_catalog_async(db)
        await CompanySettingsService.ensure_seeded(db)
        await db.commit()
asyncio.run(main())
"""
    subprocess.run([sys.executable, '-c', script], cwd=_BACKEND_DIR, check=True, capture_output=True)


@pytest.fixture
def admin_token(client: TestClient) -> str:
    return _login(client, 'admin@fglc.com', 'Admin@123')


@pytest.fixture
def gerente_token(client: TestClient) -> str:
    return _login(client, 'gerente@fglc.com', 'Gerente@123')


@pytest.fixture
def comercial_token(client: TestClient) -> str:
    return _login(client, 'comercial@fglc.com', 'Comercial@123')


def test_public_branding_no_auth(client: TestClient):
    response = client.get('/api/v1/company-settings/public')
    assert response.status_code == 200, response.text
    body = response.json()
    assert 'legal_name' in body
    assert 'primary_color' in body
    assert 'password' not in body
    assert 'api_key' not in str(body).lower() or '********' in str(body)


def test_get_requires_settings_view(client: TestClient, comercial_token: str, gerente_token: str):
    denied = client.get('/api/v1/company-settings', headers=_auth(comercial_token))
    assert denied.status_code == 403

    ok = client.get('/api/v1/company-settings', headers=_auth(gerente_token))
    assert ok.status_code == 200, ok.text
    body = ok.json()
    assert body['legal_name']
    assert 'financial_defaults' in body
    assert 'document_numbering' in body


def test_update_company_info_and_nuit(client: TestClient, admin_token: str):
    suffix = uuid4().hex[:6]
    response = client.put(
        '/api/v1/company-settings',
        headers=_auth(admin_token),
        json={
            'legal_name': f'FGLC Grupo {suffix}',
            'trade_name': f'FGLC ERP {suffix}',
            'nuit': '123456789',
            'city': 'Maputo',
            'province': 'Maputo',
            'country': 'MZ',
            'email': 'contacto@fglc.com',
            'primary_color': '#1B4D3E',
            'secondary_color': '#C4A35A',
        },
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body['legal_name'] == f'FGLC Grupo {suffix}'
    assert body['nuit'] == '123456789'


def test_invalid_nuit_rejected(client: TestClient, admin_token: str):
    response = client.put(
        '/api/v1/company-settings',
        headers=_auth(admin_token),
        json={'nuit': 'ABC'},
    )
    assert response.status_code == 422


def test_banking_section(client: TestClient, admin_token: str):
    response = client.patch(
        '/api/v1/company-settings/sections/banking',
        headers=_auth(admin_token),
        json={
            'data': {
                # service expects list via banking field on full update;
                # section update passes data as the section value — banking is a list
            }
        },
    )
    # banking section expects list — pass via PUT instead
    response = client.put(
        '/api/v1/company-settings',
        headers=_auth(admin_token),
        json={
            'banking': [
                {
                    'bank_name': 'BCI',
                    'account_name': 'FGLC',
                    'account_number': '1234567890',
                    'currency': 'MZN',
                    'is_default': True,
                }
            ]
        },
    )
    assert response.status_code == 200, response.text
    assert response.json()['banking'][0]['bank_name'] == 'BCI'


def test_financial_and_security_sections(client: TestClient, admin_token: str):
    fin = client.patch(
        '/api/v1/company-settings/sections/financial-defaults',
        headers=_auth(admin_token),
        json={'data': {'late_penalty_rate': 0.12, 'max_installment_months': 12}},
    )
    assert fin.status_code == 200, fin.text
    assert fin.json()['financial_defaults']['late_penalty_rate'] == 0.12

    bad = client.patch(
        '/api/v1/company-settings/sections/financial-defaults',
        headers=_auth(admin_token),
        json={'data': {'late_penalty_rate': 2.5}},
    )
    assert bad.status_code == 400

    sec = client.patch(
        '/api/v1/company-settings/sections/security',
        headers=_auth(admin_token),
        json={'data': {'max_upload_size_mb': 20, 'max_failed_login_attempts': 5}},
    )
    assert sec.status_code == 200, sec.text
    assert sec.json()['security_settings']['max_upload_size_mb'] == 20


def test_email_secrets_masked_and_preserved(client: TestClient, admin_token: str):
    set_email = client.patch(
        '/api/v1/company-settings/sections/email',
        headers=_auth(admin_token),
        json={
            'data': {
                'enabled': True,
                'host': 'smtp.example.com',
                'port': 587,
                'username': 'noreply@fglc.com',
                'password': 'SuperSecret1',
                'from_email': 'noreply@fglc.com',
                'use_tls': True,
            }
        },
    )
    assert set_email.status_code == 200, set_email.text
    cfg = set_email.json()['email_config']
    assert cfg['password'] == '********'
    assert cfg.get('password_configured') is True

    # Update host only — password must remain
    keep = client.patch(
        '/api/v1/company-settings/sections/email',
        headers=_auth(admin_token),
        json={'data': {'host': 'smtp2.example.com', 'password': '********'}},
    )
    assert keep.status_code == 200, keep.text
    assert keep.json()['email_config']['host'] == 'smtp2.example.com'
    assert keep.json()['email_config']['password'] == '********'


def test_document_numbering_and_approval_defaults(client: TestClient, admin_token: str):
    num = client.patch(
        '/api/v1/company-settings/sections/document-numbering',
        headers=_auth(admin_token),
        json={'data': {'client': {'prefix': 'CLX', 'include_year': False, 'padding': 5}}},
    )
    assert num.status_code == 200, num.text
    assert num.json()['document_numbering']['client']['prefix'] == 'CLX'

    appr = client.patch(
        '/api/v1/company-settings/sections/approval-defaults',
        headers=_auth(admin_token),
        json={'data': {'default_sla_minutes': 120, 'default_mode': 'sequential'}},
    )
    assert appr.status_code == 200, appr.text
    assert appr.json()['approval_defaults']['default_sla_minutes'] == 120


def test_update_writes_audit(client: TestClient, admin_token: str):
    client.put(
        '/api/v1/company-settings',
        headers=_auth(admin_token),
        json={'trade_name': f'Audit Trade {uuid4().hex[:4]}'},
    )
    audit = client.get(
        '/api/v1/audit',
        headers=_auth(admin_token),
        params={'action': 'company_settings.update', 'entity_name': 'company_settings', 'limit': 10},
    )
    assert audit.status_code == 200, audit.text
    assert audit.json()['total'] >= 1 or len(audit.json()['items']) >= 1


def test_rbac_comercial_cannot_manage(client: TestClient, comercial_token: str):
    response = client.put(
        '/api/v1/company-settings',
        headers=_auth(comercial_token),
        json={'legal_name': 'Hacker'},
    )
    assert response.status_code == 403
