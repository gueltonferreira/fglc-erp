"""Customer go-live: FGLC admin can create developments when enforcement is off."""

from __future__ import annotations

from uuid import uuid4

import pytest
from fastapi.testclient import TestClient


def _login(client: TestClient) -> str:
    response = client.post(
        '/api/v1/auth/login',
        json={'email': 'admin@fglc.com', 'password': 'Admin@123'},
        headers={'X-Tenant-Slug': 'fglc'},
    )
    assert response.status_code == 200, response.text
    return response.json()['access_token']


@pytest.fixture(autouse=True)
def disable_zentra_development_gate(monkeypatch):
    monkeypatch.setattr('app.core.config.settings.enforce_development_create', False)


def test_admin_creates_development_directly(client: TestClient):
    token = _login(client)
    headers = {'Authorization': f'Bearer {token}', 'X-Tenant-Slug': 'fglc'}
    suffix = uuid4().hex[:8]
    payload = {
        'code': f'GO-{suffix}',
        'name': f'Go-live Dev {suffix}',
        'status': 'planning',
        'country': 'Moçambique',
        'is_active': True,
    }
    response = client.post('/api/v1/developments', json=payload, headers=headers)
    assert response.status_code == 201, response.text
    body = response.json()
    assert body['code'] == payload['code']
    assert body['id']

    listed = client.get(
        f'/api/v1/developments?search={payload["code"]}',
        headers=headers,
    )
    assert listed.status_code == 200
    assert any(item['code'] == payload['code'] for item in listed.json()['items'])


def test_capabilities_reflects_ops_mode(client: TestClient):
    token = _login(client)
    response = client.get(
        '/api/v1/platform/capabilities',
        headers={'Authorization': f'Bearer {token}', 'X-Tenant-Slug': 'fglc'},
    )
    assert response.status_code == 200
    assert response.json()['development_create_requires_zentra_approval'] is False
