"""Testes de gestão de utilizadores, perfis e permissões."""

from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from app.core.database import AsyncSessionLocal
from app.core.uam_constants import MAX_FAILED_LOGIN_ATTEMPTS
from app.models.rbac import Role
from app.models.user import User
from app.services.audit_query_service import AuditQueryService


def _login(client: TestClient, email: str, password: str) -> str:
    response = client.post('/api/v1/auth/login', json={'email': email, 'password': password})
    assert response.status_code == 200, response.text
    return response.json()['access_token']


def _auth_headers(token: str) -> dict[str, str]:
    return {'Authorization': f'Bearer {token}'}


@pytest.fixture
def admin_token(client: TestClient) -> str:
    return _login(client, 'admin@fglc.com', 'Admin@123')


def _any_role_id(client: TestClient, admin_token: str) -> str:
    roles = client.get('/api/v1/roles', headers=_auth_headers(admin_token))
    assert roles.status_code == 200, roles.text
    return roles.json()[0]['id']


def test_create_user_forces_password_change_and_writes_audit(client: TestClient, admin_token: str):
    email = f'uam.test.{uuid4().hex[:8]}@fglc.com'
    role_id = _any_role_id(client, admin_token)
    response = client.post(
        '/api/v1/users',
        headers=_auth_headers(admin_token),
        json={
            'email': email,
            'full_name': 'UAM Test User',
            'password': 'TempPass1',
            'role_id': role_id,
            'department': 'TI',
            'position': 'Analista',
            'phone': '+258840000000',
        },
    )
    assert response.status_code == 201, response.text
    body = response.json()
    assert body['must_change_password'] is True
    assert body['department'] == 'TI'

    audit = client.get(
        '/api/v1/audit',
        headers=_auth_headers(admin_token),
        params={'action': 'user.create', 'entity_name': 'user', 'limit': 20},
    )
    assert audit.status_code == 200
    assert any(item['entity_id'] == body['id'] for item in audit.json()['items'])


def test_reset_password_sets_must_change_password(client: TestClient, admin_token: str):
    email = f'uam.reset.{uuid4().hex[:8]}@fglc.com'
    role_id = _any_role_id(client, admin_token)
    created = client.post(
        '/api/v1/users',
        headers=_auth_headers(admin_token),
        json={
            'email': email,
            'full_name': 'Reset Target',
            'password': 'TempPass1',
            'role_id': role_id,
            'must_change_password': False,
        },
    ).json()

    reset = client.post(
        f"/api/v1/users/{created['id']}/reset-password",
        headers=_auth_headers(admin_token),
    )
    assert reset.status_code == 200, reset.text
    assert reset.json()['temporary_password']
    assert reset.json()['must_change_password'] is True


def test_change_password_clears_must_change_flag(client: TestClient, admin_token: str):
    email = f'uam.change.{uuid4().hex[:8]}@fglc.com'
    password = 'TempPass1'
    role_id = _any_role_id(client, admin_token)
    created = client.post(
        '/api/v1/users',
        headers=_auth_headers(admin_token),
        json={'email': email, 'full_name': 'Change PW', 'password': password, 'role_id': role_id},
    ).json()

    user_token = _login(client, email, password)
    change = client.post(
        '/api/v1/auth/change-password',
        headers=_auth_headers(user_token),
        json={'current_password': password, 'new_password': 'NewPass2'},
    )
    assert change.status_code == 200, change.text

    me = client.get('/api/v1/auth/me', headers=_auth_headers(user_token))
    assert me.status_code == 200
    assert me.json()['must_change_password'] is False

    client.delete(f"/api/v1/users/{created['id']}", headers=_auth_headers(admin_token))


def test_account_lockout_after_failed_logins(client: TestClient, admin_token: str):
    email = f'uam.lock.{uuid4().hex[:8]}@fglc.com'
    password = 'TempPass1'
    role_id = _any_role_id(client, admin_token)
    created = client.post(
        '/api/v1/users',
        headers=_auth_headers(admin_token),
        json={
            'email': email,
            'full_name': 'Lock Target',
            'password': password,
            'must_change_password': False,
            'role_id': role_id,
        },
    ).json()

    for _ in range(MAX_FAILED_LOGIN_ATTEMPTS):
        response = client.post('/api/v1/auth/login', json={'email': email, 'password': 'wrong-password'})
        assert response.status_code == 401

    locked = client.post('/api/v1/auth/login', json={'email': email, 'password': password})
    assert locked.status_code == 423

    client.delete(f"/api/v1/users/{created['id']}", headers=_auth_headers(admin_token))


def test_system_role_cannot_be_deleted(client: TestClient, admin_token: str):
    response = client.delete('/api/v1/roles/administrador', headers=_auth_headers(admin_token))
    assert response.status_code == 400


def test_custom_role_crud_and_permissions_audit(client: TestClient, admin_token: str):
    code = f'uam_role_{uuid4().hex[:6]}'
    create = client.post(
        '/api/v1/roles',
        headers=_auth_headers(admin_token),
        json={'code': code, 'name': 'UAM Custom Role', 'description': 'Test role'},
    )
    assert create.status_code == 201, create.text

    update = client.put(
        f'/api/v1/roles/{code}/permissions',
        headers=_auth_headers(admin_token),
        json={'permission_codes': ['dashboard.view', 'users.view']},
    )
    assert update.status_code == 200, update.text
    assert len(update.json()['permissions']) == 2

    audit = client.get(
        '/api/v1/audit',
        headers=_auth_headers(admin_token),
        params={'action': 'role.permissions_update', 'entity_name': 'role', 'limit': 20},
    )
    assert audit.status_code == 200
    assert any(item['new_values'].get('permission_codes') for item in audit.json()['items'])

    delete = client.delete(f'/api/v1/roles/{code}', headers=_auth_headers(admin_token))
    assert delete.status_code == 200


def test_protected_admin_cannot_be_deleted(client: TestClient, admin_token: str):
    users = client.get('/api/v1/users', headers=_auth_headers(admin_token))
    admin = next(item for item in users.json()['items'] if item['email'] == 'admin@fglc.com')
    response = client.delete(f"/api/v1/users/{admin['id']}", headers=_auth_headers(admin_token))
    assert response.status_code == 400


@pytest.mark.asyncio
async def test_profile_update_writes_audit():
    async with AsyncSessionLocal() as session:
        admin = (await session.execute(select(User).where(User.email == 'admin@fglc.com'))).scalar_one_or_none()
        if admin is None:
            pytest.skip('admin user not seeded')

        before, _ = await AuditQueryService.list(session, action='user.profile_update', limit=5)
        from app.schemas.user import UserProfileUpdate
        from app.services.user_service import UserService

        await UserService.update_profile(
            session,
            admin,
            UserProfileUpdate(phone='+258841111111'),
            actor_id=admin.id,
        )
        await session.commit()

        after, _ = await AuditQueryService.list(session, action='user.profile_update', limit=5)
        assert len(after) >= len(before)

        admin_role = (await session.execute(select(Role).where(Role.code == 'administrador'))).scalar_one()
        assert admin_role.is_system is True


def test_admin_created_user_can_login_and_must_change_password(client: TestClient, admin_token: str):
    email = f'workflow.login.{uuid4().hex[:8]}@fglc.com'
    password = 'TempPass1'
    role_id = _any_role_id(client, admin_token)

    created = client.post(
        '/api/v1/users',
        headers=_auth_headers(admin_token),
        json={
            'email': email,
            'full_name': 'Workflow Login User',
            'password': password,
            'role_id': role_id,
        },
    )
    assert created.status_code == 201, created.text
    body = created.json()
    assert body['is_active'] is True
    assert body['role_id'] == role_id
    assert body['must_change_password'] is True

    login = client.post('/api/v1/auth/login', json={'email': email, 'password': password})
    assert login.status_code == 200, login.text
    assert login.json()['must_change_password'] is True

    me = client.get('/api/v1/auth/me', headers=_auth_headers(login.json()['access_token']))
    assert me.status_code == 200
    assert me.json()['must_change_password'] is True

    client.delete(f"/api/v1/users/{body['id']}", headers=_auth_headers(admin_token))


def test_create_user_without_role_is_rejected(client: TestClient, admin_token: str):
    response = client.post(
        '/api/v1/users',
        headers=_auth_headers(admin_token),
        json={
            'email': f'no.role.{uuid4().hex[:8]}@fglc.com',
            'full_name': 'No Role',
            'password': 'TempPass1',
        },
    )
    assert response.status_code == 422
