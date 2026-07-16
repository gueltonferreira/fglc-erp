#!/usr/bin/env python3
"""Validação rápida do módulo User & Access Management via API."""

from __future__ import annotations

import sys
from uuid import uuid4

import httpx

BASE = 'http://localhost:8000/api/v1'
ADMIN = ('admin@fglc.com', 'Admin@123')


def login(client: httpx.Client, email: str, password: str) -> str:
    r = client.post(f'{BASE}/auth/login', json={'email': email, 'password': password})
    r.raise_for_status()
    return r.json()['access_token']


def headers(token: str) -> dict[str, str]:
    return {'Authorization': f'Bearer {token}'}


def check(name: str, ok: bool, detail: str = '') -> bool:
    status = 'PASS' if ok else 'FAIL'
    print(f'[{status}] {name}' + (f' — {detail}' if detail else ''))
    return ok


def main() -> int:
    results: list[bool] = []
    suffix = uuid4().hex[:8]
    test_email = f'uam.validate.{suffix}@fglc.com'
    test_password = 'TempPass1'
    role_code = f'uam_val_{suffix[:6]}'

    with httpx.Client(timeout=30.0) as client:
        try:
            admin_token = login(client, *ADMIN)
        except Exception as exc:
            print(f'[FAIL] Admin login — {exc}')
            return 1

        roles = client.get(f'{BASE}/roles', headers=headers(admin_token))
        roles.raise_for_status()
        role_id = roles.json()[0]['id']

        # Create user
        create = client.post(
            f'{BASE}/users',
            headers=headers(admin_token),
            json={
                'email': test_email,
                'full_name': 'UAM Validation',
                'password': test_password,
                'department': 'QA',
                'role_id': role_id,
            },
        )
        results.append(check('Create user', create.status_code == 201))
        user_id = create.json().get('id') if create.status_code == 201 else None
        results.append(
            check(
                'Force password change on create',
                create.status_code == 201 and create.json().get('must_change_password') is True,
            )
        )

        # User login + change password
        if user_id:
            user_token = login(client, test_email, test_password)
            change = client.post(
                f'{BASE}/auth/change-password',
                headers=headers(user_token),
                json={'current_password': test_password, 'new_password': 'NewPass2'},
            )
            results.append(check('Change password', change.status_code == 200))
            me = client.get(f'{BASE}/auth/me', headers=headers(user_token))
            results.append(
                check(
                    'Clear must_change_password',
                    me.status_code == 200 and me.json().get('must_change_password') is False,
                )
            )

            reset = client.post(f'{BASE}/users/{user_id}/reset-password', headers=headers(admin_token))
            results.append(check('Reset password', reset.status_code == 200 and bool(reset.json().get('temporary_password'))))

        # Role CRUD
        role_create = client.post(
            f'{BASE}/roles',
            headers=headers(admin_token),
            json={'code': role_code, 'name': 'Validation Role'},
        )
        results.append(check('Create custom role', role_create.status_code == 201))

        perms = client.put(
            f'{BASE}/roles/{role_code}/permissions',
            headers=headers(admin_token),
            json={'permission_codes': ['dashboard.view', 'audit.view']},
        )
        results.append(check('Assign permissions', perms.status_code == 200 and len(perms.json().get('permissions', [])) == 2))

        sys_role = client.delete(f'{BASE}/roles/administrador', headers=headers(admin_token))
        results.append(check('Protect system role', sys_role.status_code == 400))

        audit = client.get(
            f'{BASE}/audit',
            headers=headers(admin_token),
            params={'action': 'role.create', 'entity_name': 'role', 'limit': 10},
        )
        results.append(check('Audit role changes', audit.status_code == 200))

        client.delete(f'{BASE}/roles/{role_code}', headers=headers(admin_token))
        if user_id:
            client.delete(f'{BASE}/users/{user_id}', headers=headers(admin_token))

    passed = sum(results)
    total = len(results)
    print(f'\nUAM validation: {passed}/{total} passed')
    return 0 if passed == total else 1


if __name__ == '__main__':
    raise SystemExit(main())
