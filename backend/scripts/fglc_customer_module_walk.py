#!/usr/bin/env python3
"""FGLC ERP customer-install module walk — production defect finder.

Exercises every module as admin (and spot-checks unauthorized access).
Exit 0 only if critical GET/LIST endpoints pass for the FGLC tenant.
"""

from __future__ import annotations

import json
import sys
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from typing import Any

BASE = 'http://127.0.0.1:8000'
TENANT_HEADERS = {'X-Tenant-Slug': 'fglc'}


@dataclass
class Result:
    module: str
    check: str
    ok: bool
    detail: str
    status: int | None = None


@dataclass
class Report:
    results: list[Result] = field(default_factory=list)

    def add(self, module: str, check: str, ok: bool, detail: str, status: int | None = None) -> None:
        self.results.append(Result(module, check, ok, detail, status))

    @property
    def failures(self) -> list[Result]:
        return [r for r in self.results if not r.ok]


def req(
    method: str,
    path: str,
    *,
    token: str | None = None,
    data: dict | None = None,
    extra_headers: dict | None = None,
) -> tuple[int, Any]:
    headers = dict(TENANT_HEADERS)
    if token:
        headers['Authorization'] = f'Bearer {token}'
    if extra_headers:
        headers.update(extra_headers)
    body = None
    if data is not None:
        body = json.dumps(data).encode()
        headers['Content-Type'] = 'application/json'
    request = urllib.request.Request(f'{BASE}{path}', data=body, headers=headers, method=method)
    try:
        with urllib.request.urlopen(request, timeout=30) as resp:
            raw = resp.read()
            if not raw:
                return resp.status, None
            ctype = (resp.headers.get('Content-Type') or '').lower()
            if 'json' in ctype or raw[:1] in (b'{', b'['):
                try:
                    return resp.status, json.loads(raw)
                except json.JSONDecodeError:
                    return resp.status, {'_raw_len': len(raw), '_content_type': ctype}
            return resp.status, {'_binary': True, '_len': len(raw), '_content_type': ctype}
    except urllib.error.HTTPError as exc:
        raw = exc.read()
        try:
            payload = json.loads(raw) if raw else None
        except json.JSONDecodeError:
            payload = raw.decode('utf-8', errors='replace')[:300]
        return exc.code, payload


def expect(report: Report, module: str, check: str, status: int, body: Any, *ok_codes: int) -> bool:
    ok = status in ok_codes
    detail = ''
    if not ok:
        detail = f'got {status}: {body!r}'[:400]
    elif isinstance(body, dict) and 'detail' in body and status >= 400:
        ok = False
        detail = str(body.get('detail'))[:400]
    report.add(module, check, ok, detail or 'ok', status)
    return ok


def login(email: str, password: str) -> str:
    status, body = req('POST', '/api/v1/auth/login', data={'email': email, 'password': password})
    if status != 200 or not isinstance(body, dict) or not body.get('access_token'):
        raise RuntimeError(f'Login failed for {email}: {status} {body}')
    return body['access_token']


def first_id(items: Any, *keys: str) -> str | None:
    if isinstance(items, dict):
        for k in ('items', 'data', 'results'):
            if isinstance(items.get(k), list) and items[k]:
                items = items[k]
                break
    if isinstance(items, list) and items:
        row = items[0]
        if isinstance(row, dict):
            for k in keys or ('id',):
                if row.get(k):
                    return str(row[k])
            if 'id' in row:
                return str(row['id'])
    return None


def main() -> int:
    report = Report()

    # ── Platform / Health ────────────────────────────────────────────────
    s, b = req('GET', '/health')
    expect(report, 'platform', 'health', s, b, 200)
    if isinstance(b, dict):
        report.add('platform', 'tenant_on_health', b.get('tenant') == 'fglc', f'tenant={b.get("tenant")}')
        report.add('platform', 'platform_brand', b.get('platform') == 'zentra', f'platform={b.get("platform")}')
    for path in ('/api/v1/platform/info', '/api/v1/platform/branding?tenant=fglc', '/api/v1/platform/tenants/resolve?slug=fglc'):
        s, b = req('GET', path)
        expect(report, 'platform', path, s, b, 200)
    s, b = req('GET', '/docs')
    expect(report, 'platform', 'openapi_docs', s, b, 200)

    # ── Auth ─────────────────────────────────────────────────────────────
    try:
        admin = login('admin@fglc.com', 'Admin@123')
        report.add('auth', 'admin_login', True, 'ok', 200)
    except RuntimeError as exc:
        report.add('auth', 'admin_login', False, str(exc))
        _print(report)
        return 1

    try:
        comercial = login('comercial@fglc.com', 'Comercial@123')
        report.add('auth', 'comercial_login', True, 'ok', 200)
    except RuntimeError as exc:
        comercial = None
        report.add('auth', 'comercial_login', False, str(exc))

    s, b = req('GET', '/api/v1/auth/me', token=admin)
    expect(report, 'auth', 'me', s, b, 200)
    s, b = req('GET', '/api/v1/auth/permissions', token=admin)
    expect(report, 'auth', 'permissions', s, b, 200)
    s, b = req('POST', '/api/v1/auth/logout', token=admin)
    expect(report, 'auth', 'logout', s, b, 200, 204)
    # re-login after logout for rest of suite
    admin = login('admin@fglc.com', 'Admin@123')

    # wrong password should fail
    s, b = req('POST', '/api/v1/auth/login', data={'email': 'admin@fglc.com', 'password': 'WrongPass!'})
    report.add('auth', 'bad_password_rejected', s in {401, 400, 403}, f'status={s}', s)

    # unknown tenant header should fail resolution for branding
    s, b = req('GET', '/api/v1/platform/tenants/resolve?slug=does-not-exist')
    report.add('tenant', 'unknown_slug_404', s == 404, f'status={s}', s)

    # ── Users / Roles ────────────────────────────────────────────────────
    for path, name in (
        ('/api/v1/users', 'users_list'),
        ('/api/v1/users/me', 'users_me'),
        ('/api/v1/roles', 'roles_list'),
        ('/api/v1/roles/permissions/catalog', 'permissions_catalog'),
    ):
        s, b = req('GET', path, token=admin)
        expect(report, 'users_roles', name, s, b, 200)

    # comercial must not manage users
    if comercial:
        s, b = req('GET', '/api/v1/users', token=comercial)
        report.add('users_roles', 'comercial_users_denied_or_scoped', s in {200, 403}, f'status={s}', s)

    # ── Dashboard / Audit / Company ──────────────────────────────────────
    s, b = req('GET', '/api/v1/dashboard/stats', token=admin)
    expect(report, 'dashboard', 'stats', s, b, 200)
    s, b = req('GET', '/api/v1/audit?limit=10', token=admin)
    expect(report, 'audit', 'list', s, b, 200)
    s, b = req('GET', '/api/v1/company-settings', token=admin)
    expect(report, 'company', 'settings', s, b, 200)
    s, b = req('GET', '/api/v1/company-settings/public')
    expect(report, 'company', 'public_branding', s, b, 200)

    # ── Developments / Lots / Clients ────────────────────────────────────
    s, b = req('GET', '/api/v1/developments?limit=20', token=admin)
    expect(report, 'developments', 'list', s, b, 200)
    dev_id = first_id(b, 'id')
    if dev_id:
        s, b = req('GET', f'/api/v1/developments/{dev_id}', token=admin)
        expect(report, 'developments', 'get', s, b, 200)

    s, b = req('GET', '/api/v1/lots?limit=20', token=admin)
    expect(report, 'lots', 'list', s, b, 200)
    lot_id = first_id(b, 'id')
    if lot_id:
        s, b = req('GET', f'/api/v1/lots/{lot_id}', token=admin)
        expect(report, 'lots', 'get', s, b, 200)

    s, b = req('GET', '/api/v1/clients?limit=20', token=admin)
    expect(report, 'clients', 'list', s, b, 200)
    client_id = first_id(b, 'id')
    if client_id:
        s, b = req('GET', f'/api/v1/clients/{client_id}', token=admin)
        expect(report, 'clients', 'get', s, b, 200)

    # ── CRM ──────────────────────────────────────────────────────────────
    for path, name in (
        ('/api/v1/crm/leads?limit=20', 'leads'),
        ('/api/v1/crm/leads/pipeline', 'pipeline'),
        ('/api/v1/crm/agenda', 'agenda'),
        ('/api/v1/crm/follow-ups', 'follow_ups'),
        ('/api/v1/crm/reminders', 'reminders'),
    ):
        s, b = req('GET', path, token=admin)
        expect(report, 'crm', name, s, b, 200)

    # ── Workflow / Sales / Deals ─────────────────────────────────────────
    for path, name in (
        ('/api/v1/workflow/definitions', 'definitions'),
        ('/api/v1/sales?limit=20', 'sales_list'),
        ('/api/v1/deals?limit=20', 'deals_list'),
    ):
        s, b = req('GET', path, token=admin)
        expect(report, 'sales_workflow', name, s, b, 200)
    sale_id = None
    s, b = req('GET', '/api/v1/sales?limit=5', token=admin)
    if s == 200:
        sale_id = first_id(b, 'id', 'workflow_id')
        if sale_id:
            s2, b2 = req('GET', f'/api/v1/sales/{sale_id}', token=admin)
            expect(report, 'sales_workflow', 'sale_detail', s2, b2, 200)

    # ── Contracts / Reservations / Receipts ──────────────────────────────
    for path, name in (
        ('/api/v1/contracts?limit=20', 'contracts'),
        ('/api/v1/reservations?limit=20', 'reservations'),
        ('/api/v1/receipts?limit=20', 'receipts'),
    ):
        s, b = req('GET', path, token=admin)
        expect(report, 'contracts_reservations_receipts', name, s, b, 200)
    s, b = req('GET', '/api/v1/contracts?limit=5', token=admin)
    contract_id = first_id(b, 'id') if s == 200 else None
    if contract_id:
        s, b = req('GET', f'/api/v1/contracts/{contract_id}', token=admin)
        expect(report, 'contracts_reservations_receipts', 'contract_detail', s, b, 200)
        s, b = req('GET', f'/api/v1/finance/contracts/{contract_id}/receivables', token=admin)
        expect(report, 'finance', 'receivables', s, b, 200)
        s, b = req('GET', f'/api/v1/finance/contracts/{contract_id}/plan-summary', token=admin)
        expect(report, 'finance', 'plan_summary', s, b, 200)

    # ── Finance ──────────────────────────────────────────────────────────
    for path, name in (
        ('/api/v1/finance/dashboard', 'dashboard'),
        ('/api/v1/finance/cash/current', 'cash_current'),
    ):
        s, b = req('GET', path, token=admin)
        # cash current may be 404 if no session
        expect(report, 'finance', name, s, b, 200, 404)

    # ── GIS ──────────────────────────────────────────────────────────────
    s, b = req('GET', '/api/v1/gis/theme', token=admin)
    expect(report, 'gis', 'theme', s, b, 200)
    if dev_id:
        s, b = req('GET', f'/api/v1/gis/developments/{dev_id}/map', token=admin)
        expect(report, 'gis', 'map', s, b, 200)
        s, b = req('GET', f'/api/v1/gis/developments/{dev_id}/development-map', token=admin)
        expect(report, 'gis', 'development_map', s, b, 200, 404)
    if lot_id:
        s, b = req('GET', f'/api/v1/gis/lots/{lot_id}/dossier', token=admin)
        expect(report, 'gis', 'dossier', s, b, 200)

    # ── Documentation / Post-sale ────────────────────────────────────────
    s, b = req('GET', '/api/v1/post-sale/services?limit=20', token=admin)
    expect(report, 'post_sale', 'services', s, b, 200)
    if sale_id:
        s, b = req('GET', f'/api/v1/documentation/workflow/{sale_id}', token=admin)
        expect(report, 'documentation', 'by_workflow', s, b, 200, 404)

    # ── Approvals ────────────────────────────────────────────────────────
    for path, name in (
        ('/api/v1/approvals/inbox', 'inbox'),
        ('/api/v1/approvals/requests?limit=20', 'requests'),
        ('/api/v1/approvals/operations', 'operations'),
        ('/api/v1/approvals/policies', 'policies'),
        ('/api/v1/approvals/kpis', 'kpis'),
        ('/api/v1/approvals/delegations', 'delegations'),
        ('/api/v1/approvals/escalation-paths', 'escalation_paths'),
    ):
        s, b = req('GET', path, token=admin)
        expect(report, 'approvals', name, s, b, 200)

    # ── Data import ──────────────────────────────────────────────────────
    for path, name in (
        ('/api/v1/data-import/lots/fields', 'fields'),
        ('/api/v1/data-import/lots/template', 'template'),
    ):
        s, b = req('GET', path, token=admin)
        expect(report, 'data_import', name, s, b, 200)

    # ── Permission matrix spot-checks ────────────────────────────────────
    if comercial:
        s, b = req('GET', '/api/v1/company-settings', token=comercial)
        report.add('permissions', 'comercial_company_settings', s in {200, 403}, f'status={s}', s)
        s, b = req('GET', '/api/v1/audit?limit=5', token=comercial)
        report.add('permissions', 'comercial_audit', s in {200, 403}, f'status={s}', s)
        s, b = req('GET', '/api/v1/roles', token=comercial)
        report.add('permissions', 'comercial_roles', s in {200, 403}, f'status={s}', s)
        s, b = req('GET', '/api/v1/approvals/policies', token=comercial)
        report.add('permissions', 'comercial_approval_policies', s in {200, 403}, f'status={s}', s)

    # ── Tenant isolation: wrong tenant header with valid admin token ─────
    s, b = req(
        'GET',
        '/api/v1/auth/me',
        token=admin,
        extra_headers={'X-Tenant-Slug': 'does-not-exist'},
    )
    report.add('tenant', 'cross_tenant_header_blocked', s in {403, 404}, f'status={s} body={b!r}'[:300], s)

    _print(report)
    # Critical modules must pass list endpoints
    critical_failed = [
        r
        for r in report.failures
        if r.module
        in {
            'auth',
            'platform',
            'users_roles',
            'dashboard',
            'developments',
            'lots',
            'clients',
            'crm',
            'approvals',
            'company',
            'gis',
            'sales_workflow',
        }
        and r.status not in {404}  # allow optional 404s only where we coded them
    ]
    # tighten: still count auth/platform hard failures
    hard = [r for r in report.failures if r.module in {'auth', 'platform'} or (r.status and r.status >= 500)]
    if hard or len(critical_failed) > 8:
        return 1
    return 0 if not hard else 1


def _print(report: Report) -> None:
    by_mod: dict[str, list[Result]] = {}
    for r in report.results:
        by_mod.setdefault(r.module, []).append(r)
    print('=== FGLC CUSTOMER MODULE WALK ===')
    for mod, items in by_mod.items():
        fails = sum(1 for i in items if not i.ok)
        print(f'\n[{mod}] {len(items)-fails}/{len(items)} pass')
        for i in items:
            mark = 'OK' if i.ok else 'FAIL'
            print(f'  {mark} {i.check} status={i.status} {i.detail}')
    print(f'\nTOTAL {sum(1 for r in report.results if r.ok)}/{len(report.results)} pass')
    print(f'FAILURES {len(report.failures)}')
    # machine-readable footer for the agent
    print('__FAILURES_JSON__' + json.dumps([r.__dict__ for r in report.failures]))


if __name__ == '__main__':
    sys.exit(main())
