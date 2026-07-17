"""Regression tests for authentication readiness and login."""

from __future__ import annotations

import os

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from app.core.auth_readiness import ADMIN_EMAIL, ADMIN_PASSWORD, assess_authentication_readiness
from app.core.database import AsyncSessionLocal
from app.core.security import decode_token
from app.core.startup_validation import check_authentication_readiness
from app.models.user import User
from app.platform.tenancy.context import tenant_context
from app.platform.tenancy.service import ensure_default_tenant, tenant_to_context


@pytest.mark.asyncio
async def test_admin_user_exists_and_password_hash_matches():
    async with AsyncSessionLocal() as db:
        tenant = await ensure_default_tenant(db)
        with tenant_context(tenant_to_context(tenant)):
            user = (
                await db.execute(
                    select(User).where(User.email == ADMIN_EMAIL, User.deleted_at.is_(None))
                )
            ).scalar_one_or_none()

            assert user is not None, (
                f'Admin user {ADMIN_EMAIL!r} missing — run python -m app.scripts.seed_rbac'
            )
            assert user.is_active is True
            assert user.is_superuser or user.role_id is not None

            snapshot = await assess_authentication_readiness(db)
            assert snapshot.ready is True
            assert snapshot.admin_email == ADMIN_EMAIL


@pytest.mark.asyncio
async def test_authentication_startup_check_passes():
    result = await check_authentication_readiness()
    assert result.ok, result.detail


def test_login_endpoint_returns_200_and_jwt(client: TestClient):
    response = client.post(
        '/api/v1/auth/login',
        json={'email': ADMIN_EMAIL, 'password': ADMIN_PASSWORD},
    )
    assert response.status_code == 200, response.text

    body = response.json()
    assert body['token_type'] == 'bearer'
    assert isinstance(body['access_token'], str) and body['access_token']
    assert isinstance(body['refresh_token'], str) and body['refresh_token']

    payload = decode_token(body['access_token'])
    assert payload['type'] == 'access'
    assert payload.get('role') == 'administrador'
    assert isinstance(payload.get('permissions'), list)
    assert payload.get('tenant_id')


def test_health_includes_authentication_readiness(client: TestClient):
    response = client.get('/health')
    assert response.status_code == 200

    body = response.json()
    assert body['status'] == 'healthy'
    assert body['auth']['ready'] is True
    assert body['auth']['admin_email'] == os.getenv('ADMIN_EMAIL', 'admin@fglc.com')
