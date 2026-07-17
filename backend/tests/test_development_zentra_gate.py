"""Production rule: FGLC is a customer tenant — development create needs PLATFORM_ADMIN."""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from app.modules.approvals.constants import GatewayStatus

_BACKEND_DIR = Path(__file__).resolve().parents[1]

os.environ['FGLC_ENFORCE_DEVELOPMENT_CREATE'] = '1'


@pytest.fixture(autouse=True)
def enforce_zentra_development_gate(monkeypatch):
    monkeypatch.setattr('app.core.config.settings.enforce_development_create', True)


def _login(client: TestClient, email: str, password: str) -> str:
    response = client.post(
        '/api/v1/auth/login',
        json={'email': email, 'password': password},
        headers={'X-Tenant-Slug': 'fglc'},
    )
    assert response.status_code == 200, response.text
    return response.json()['access_token']


def _headers(token: str) -> dict[str, str]:
    return {'Authorization': f'Bearer {token}', 'X-Tenant-Slug': 'fglc'}


@pytest.fixture(scope='module', autouse=True)
def ensure_platform_gate_seeded():
    """Seed RBAC + approval catalog + PLATFORM_ADMIN in a subprocess (avoid loop clash)."""
    script = """
import asyncio
from sqlalchemy import select
from app.core.database import AsyncSessionLocal
from app.core.permissions import RoleCode
from app.core.rbac_sync import sync_rbac_catalog_async
from app.models.rbac import Role
from app.models.user import User
from app.modules.approvals.seed import ensure_approval_catalog
from app.modules.approvals.services.handlers import register_approval_handlers
from app.schemas.user import UserCreate
from app.services.user_service import UserService
from app.platform.tenancy.context import tenant_context
from app.platform.tenancy.service import ensure_default_tenant, tenant_to_context

async def main():
    register_approval_handlers()
    async with AsyncSessionLocal() as db:
        tenant = await ensure_default_tenant(db)
        await db.commit()
        ctx = tenant_to_context(tenant)
    with tenant_context(ctx):
        async with AsyncSessionLocal() as db:
            await sync_rbac_catalog_async(db)
            await ensure_approval_catalog(db)
            role = (await db.execute(select(Role).where(Role.code == RoleCode.PLATFORM_ADMIN))).scalar_one()
            email = 'platform.admin@zentra.io'
            user = (
                await db.execute(select(User).where(User.email == email, User.deleted_at.is_(None)))
            ).scalar_one_or_none()
            if user is None:
                await UserService.create(
                    db,
                    UserCreate(
                        email=email,
                        full_name='Zentra Platform Admin',
                        password='Platform@123',
                        role_id=role.id,
                        must_change_password=False,
                    ),
                    is_superuser=False,
                    role_id=role.id,
                )
            else:
                user.role_id = role.id
                user.is_superuser = False
            await db.commit()

asyncio.run(main())
"""
    result = subprocess.run(
        [sys.executable, '-c', script],
        cwd=_BACKEND_DIR,
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0, result.stderr or result.stdout


@pytest.mark.asyncio
async def test_customer_admin_lacks_platform_permissions():
    from sqlalchemy import select

    from app.core.database import AsyncSessionLocal
    from app.core.permissions import PLATFORM_PERMISSION_CODE_VALUES, customer_permission_codes
    from app.core.rbac_sync import sync_rbac_catalog_async
    from app.models.user import User
    from app.services.permission_service import PermissionService

    async with AsyncSessionLocal() as db:
        await sync_rbac_catalog_async(db)
        await db.commit()
        admin = (
            await db.execute(select(User).where(User.email == 'admin@fglc.com', User.deleted_at.is_(None)))
        ).scalar_one()
        perms = await PermissionService.get_user_permissions(db, admin)
        for code in PLATFORM_PERMISSION_CODE_VALUES:
            assert code not in perms
        assert len(perms) == len(customer_permission_codes())


@pytest.mark.asyncio
async def test_direct_development_create_forbidden_without_approval():
    from app.core.database import AsyncSessionLocal
    from app.schemas.development import DevelopmentCreate
    from app.services.development_service import (
        DevelopmentCreateForbiddenError,
        DevelopmentService,
    )

    async with AsyncSessionLocal() as db:
        suffix = uuid4().hex[:8]
        with pytest.raises(DevelopmentCreateForbiddenError):
            await DevelopmentService.create(
                db,
                DevelopmentCreate(code=f'DENY-{suffix}', name=f'Deny {suffix}'),
            )


def test_development_create_request_pending_for_fglc_admin(client: TestClient):
    admin_token = _login(client, 'admin@fglc.com', 'Admin@123')
    platform_token = _login(client, 'platform.admin@zentra.io', 'Platform@123')

    suffix = uuid4().hex[:8]
    payload = {
        'code': f'RC-{suffix}',
        'name': f'Requested Dev {suffix}',
        'status': 'planning',
        'country': 'Moçambique',
        'is_active': True,
    }
    response = client.post('/api/v1/developments', json=payload, headers=_headers(admin_token))
    assert response.status_code == 202, response.text
    body = response.json()
    assert body['approval_status'] == GatewayStatus.PENDING
    assert body['reference_number']
    request_id = body['request_id']

    # Row must not exist yet
    listed = client.get(f'/api/v1/developments?search={payload["code"]}', headers=_headers(admin_token))
    assert listed.status_code == 200
    assert all(item['code'] != payload['code'] for item in listed.json()['items'])

    # FGLC admin cannot approve
    denied = client.post(
        f'/api/v1/approvals/requests/{request_id}/decide',
        json={'action': 'approve', 'comment': 'customer cannot approve'},
        headers=_headers(admin_token),
    )
    assert denied.status_code == 403, denied.text

    # PLATFORM_ADMIN approves → auto-execute creates development
    approved = client.post(
        f'/api/v1/approvals/requests/{request_id}/decide',
        json={'action': 'approve', 'comment': 'Zentra approved'},
        headers=_headers(platform_token),
    )
    assert approved.status_code == 200, approved.text
    assert approved.json()['status'] in {'approved', 'executed'}

    listed_after = client.get(
        f'/api/v1/developments?search={payload["code"]}',
        headers=_headers(admin_token),
    )
    assert listed_after.status_code == 200
    items = [i for i in listed_after.json()['items'] if i['code'] == payload['code']]
    assert len(items) == 1

    # Audit trail
    audit = client.get(
        '/api/v1/audit?action=development.create.requested&limit=5',
        headers=_headers(admin_token),
    )
    assert audit.status_code == 200
    assert audit.json()['total'] >= 1 or len(audit.json().get('items') or []) >= 1


def test_customer_cannot_create_tenants_or_orgs(client: TestClient):
    token = _login(client, 'admin@fglc.com', 'Admin@123')
    headers = _headers(token)
    for method, path in [
        ('post', '/api/v1/platform/tenants'),
        ('post', '/api/v1/platform/organizations'),
        ('post', '/api/v1/platform/workspaces'),
        ('put', '/api/v1/platform/licensing'),
        ('put', '/api/v1/platform/branding/ownership'),
        ('post', '/api/v1/platform/limits/bypass'),
        ('delete', '/api/v1/platform/organizations/00000000-0000-0000-0000-000000000001'),
        ('post', '/api/v1/platform/organizations/00000000-0000-0000-0000-000000000001/archive'),
    ]:
        response = getattr(client, method)(path, headers=headers)
        assert response.status_code == 403, f'{method} {path} -> {response.status_code} {response.text}'


def test_platform_capabilities_marks_fglc_admin_as_customer(client: TestClient):
    token = _login(client, 'admin@fglc.com', 'Admin@123')
    response = client.get('/api/v1/platform/capabilities', headers=_headers(token))
    assert response.status_code == 200
    body = response.json()
    assert body['is_platform_admin'] is False
    assert body['platform_mutations_allowed'] is False
    assert body['can_approve_developments'] is False


def test_platform_admin_can_see_capabilities(client: TestClient):
    token = _login(client, 'platform.admin@zentra.io', 'Platform@123')
    response = client.get('/api/v1/platform/capabilities', headers=_headers(token))
    assert response.status_code == 200
    body = response.json()
    assert body['is_platform_admin'] is True
    assert body['can_approve_developments'] is True
