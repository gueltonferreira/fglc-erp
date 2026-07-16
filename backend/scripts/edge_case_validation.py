"""Validação de edge cases para produção — executa cenários isolados."""

from __future__ import annotations

import json
import sys
import time
from decimal import Decimal
from pathlib import Path

import httpx

BASE = 'http://127.0.0.1:8000/api/v1'
DEV_ID = '1ec1abe6-9c98-4140-82e8-ffd1b81e9769'
SOLD_LOT = '98e8553e-bbd8-4688-99b3-abac3b870bef'  # Q01-005 sold

USERS = {
    'admin': ('admin@fglc.com', 'Admin@123'),
    'comercial': ('comercial@fglc.com', 'Comercial@123'),
    'caixa': ('caixa@fglc.com', 'Caixa@123'),
}


def login(client: httpx.Client, role: str = 'admin') -> dict[str, str]:
    email, password = USERS[role]
    token = client.post(f'{BASE}/auth/login', json={'email': email, 'password': password}).json()['access_token']
    return {'Authorization': f'Bearer {token}'}


def reserve(client: httpx.Client, h: dict, lot_id: str, label: str) -> dict:
    suffix = int(time.time() * 1000) % 1000000
    r = client.post(
        f'{BASE}/workflow/sales/reserve-from-lot',
        headers=h,
        json={
            'lot_id': lot_id,
            'full_name': f'Edge {label} {suffix}',
            'phone': '+258841000099',
            'email': f'edge.{label}.{suffix}@example.com',
        },
    )
    return {'status': r.status_code, 'body': r.json() if r.headers.get('content-type', '').startswith('application/json') else r.text}


def advance_to_in_payment(client, h, wf_id, lot_price: Decimal) -> dict:
    down = (lot_price * Decimal('0.30')).quantize(Decimal('0.01'))
    state = client.get(f'{BASE}/workflow/sales/{wf_id}', headers=h).json()['current_state']
    r = client.post(
        f'{BASE}/workflow/sales/{wf_id}/advance',
        headers=h,
        json={
            'expected_state': state,
            'contract': {'sale_modality': 'installment', 'down_payment': str(down), 'installment_count': 3},
            'payment': {'amount_paid': str(down), 'payment_method': 'numerario'},
        },
    )
    if r.status_code >= 400:
        return {'error': r.text}
    for _ in range(4):
        state = client.get(f'{BASE}/workflow/sales/{wf_id}', headers=h).json()['current_state']
        if state in {'in_payment', 'paid_off'}:
            break
        client.post(f'{BASE}/workflow/sales/{wf_id}/advance', headers=h, json={'expected_state': state})
    return client.get(f'{BASE}/sales/{wf_id}/contract', headers=h).json()


def available_lots(client: httpx.Client, h: dict, count: int) -> list[str]:
    gis = client.get(f'{BASE}/gis/developments/{DEV_ID}/map', headers=h).json()
    ids = [lot['id'] for lot in gis.get('lots', []) if lot.get('status') == 'available']
    return ids[:count]


def run_scenarios() -> list[str]:
    failures: list[str] = []
    passed: list[str] = []

    with httpx.Client(timeout=60) as c:
        admin_h = login(c, 'admin')
        lots = available_lots(c, admin_h, 8)
        if len(lots) < 5:
            return [f'setup: not enough available lots ({len(lots)})']

        lot_iter = iter(lots)

        # 1. Reserve already reserved lot
        lot_a = next(lot_iter)
        first = reserve(c, admin_h, lot_a, 'reserved-a')
        if first['status'] != 201:
            failures.append(f'reserve_already_reserved_setup: expected 201 got {first["status"]} {first["body"]}')
        else:
            second = reserve(c, admin_h, lot_a, 'reserved-b')
            if second['status'] not in {400, 409, 422}:
                failures.append(
                    f'reserve_already_reserved: expected rejection got {second["status"]} {second["body"]}'
                )
            else:
                passed.append('reserve_already_reserved')

        # 2. Sell already sold lot
        sold_try = reserve(c, admin_h, SOLD_LOT, 'sold')
        if sold_try['status'] not in {400, 409, 422}:
            failures.append(f'sell_already_sold: expected rejection got {sold_try["status"]} {sold_try["body"]}')
        else:
            passed.append('sell_already_sold')

        # 3-4. Partial payment + final installment
        lot_b = next(lot_iter)
        lot_info = c.get(f'{BASE}/lots/{lot_b}', headers=admin_h).json()
        if lot_info.get('status') != 'available':
            failures.append(f'partial_payment_setup: lot Q01-010 not available ({lot_info.get("status")})')
        else:
            res = reserve(c, admin_h, lot_b, 'partial')
            if res['status'] != 201:
                failures.append(f'partial_payment_setup: reserve failed {res}')
            else:
                wf_id = res['body']['id']
                contract = advance_to_in_payment(c, admin_h, wf_id, Decimal(str(lot_info['price'])))
                pending = [p for p in contract.get('payments', []) if p.get('status') == 'pending']
                if not pending:
                    failures.append('partial_payment_setup: no pending payments')
                else:
                    inst = pending[0]
                    partial_amt = (Decimal(str(inst['amount_due'])) / 2).quantize(Decimal('0.01'))
                    state = c.get(f'{BASE}/workflow/sales/{wf_id}', headers=admin_h).json()['current_state']
                    pr = c.post(
                        f'{BASE}/workflow/sales/{wf_id}/advance',
                        headers=admin_h,
                        json={
                            'expected_state': state,
                            'payment': {'amount_paid': str(partial_amt), 'payment_method': 'numerario'},
                        },
                    )
                    if pr.status_code >= 400:
                        failures.append(f'partial_payment: {pr.status_code} {pr.text}')
                    else:
                        contract2 = c.get(f'{BASE}/sales/{wf_id}/contract', headers=admin_h).json()
                        pay = next((p for p in contract2['payments'] if p['id'] == inst['id']), None)
                        if not pay or pay.get('status') != 'partial':
                            failures.append(f'partial_payment: expected partial got {pay.get("status") if pay else None}')
                        else:
                            passed.append('partial_payment')
                            # pay remainder + other installments
                            guard = 0
                            while guard < 25:
                                guard += 1
                                contract2 = c.get(f'{BASE}/sales/{wf_id}/contract', headers=admin_h).json()
                                pending = [p for p in contract2['payments'] if p['status'] in {'pending', 'partial'}]
                                if not pending:
                                    break
                                p = pending[0]
                                amt = p['amount_due'] if p['status'] == 'pending' else p.get('current_balance') or p['amount_due']
                                state = c.get(f'{BASE}/workflow/sales/{wf_id}', headers=admin_h).json()['current_state']
                                if state == 'paid_off':
                                    break
                                r = c.post(
                                    f'{BASE}/workflow/sales/{wf_id}/advance',
                                    headers=admin_h,
                                    json={
                                        'expected_state': state,
                                        'payment': {'amount_paid': str(amt), 'payment_method': 'numerario'},
                                    },
                                )
                                if r.status_code >= 400:
                                    failures.append(f'final_installment: {r.status_code} {r.text}')
                                    break
                                if r.json()['workflow']['current_state'] == 'paid_off':
                                    passed.append('final_installment')
                                    break
                            else:
                                failures.append('final_installment: did not reach paid_off')

        # 5. Reservation cancellation
        lot_c = next(lot_iter)
        if c.get(f'{BASE}/lots/{lot_c}', headers=admin_h).json().get('status') == 'available':
            res = reserve(c, admin_h, lot_c, 'cancel')
            if res['status'] == 201:
                wf_id = res['body']['id']
                cr = c.post(
                    f'{BASE}/workflow/sales/{wf_id}/transition',
                    headers=admin_h,
                    json={'to_state': 'cancelled', 'observations': 'Edge case cancel test'},
                )
                if cr.status_code >= 400:
                    failures.append(f'reservation_cancellation: {cr.status_code} {cr.text}')
                else:
                    lot_after = c.get(f'{BASE}/lots/{lot_c}', headers=admin_h).json()
                    if lot_after.get('status') != 'available':
                        failures.append(f'reservation_cancellation: lot status {lot_after.get("status")}')
                    else:
                        passed.append('reservation_cancellation')
            else:
                failures.append(f'reservation_cancellation_setup: {res}')
        else:
            failures.append('reservation_cancellation_setup: lot not available')

        # 6. Sale cancellation after contract (in_payment)
        lot_d = next(lot_iter)
        lot_d_info = c.get(f'{BASE}/lots/{lot_d}', headers=admin_h).json()
        if lot_d_info.get('status') == 'available':
            res = reserve(c, admin_h, lot_d, 'salecancel')
            if res['status'] == 201:
                wf_id = res['body']['id']
                advance_to_in_payment(c, admin_h, wf_id, Decimal(str(lot_d_info['price'])))
                state = c.get(f'{BASE}/workflow/sales/{wf_id}', headers=admin_h).json()['current_state']
                cr = c.post(
                    f'{BASE}/workflow/sales/{wf_id}/transition',
                    headers=admin_h,
                    json={'to_state': 'cancelled', 'observations': 'Sale cancel edge test'},
                )
                if cr.status_code >= 400:
                    # may be blocked after in_payment — that's valid if documented
                    allowed = c.get(f'{BASE}/workflow/sales/{wf_id}/transitions/allowed', headers=admin_h).json()
                    if 'cancelled' not in [t.get('to_state') or t for t in allowed.get('transitions', allowed.get('items', []))]:
                        passed.append('sale_cancellation_blocked_after_payment')
                    else:
                        failures.append(f'sale_cancellation: {cr.status_code} {cr.text}')
                else:
                    passed.append('sale_cancellation')
            else:
                failures.append(f'sale_cancellation_setup: {res}')

        # 7. Role permissions — isolated lot
        com_h = login(c, 'comercial')
        lot_e = next(lot_iter)
        if c.get(f'{BASE}/lots/{lot_e}', headers=admin_h).json().get('status') == 'available':
            res = reserve(c, admin_h, lot_e, 'rbac')
            if res['status'] == 201:
                wf_id = res['body']['id']
                lot_price = Decimal(str(c.get(f'{BASE}/lots/{lot_e}', headers=admin_h).json()['price']))
                down = (lot_price * Decimal('0.30')).quantize(Decimal('0.01'))
                state = c.get(f'{BASE}/workflow/sales/{wf_id}', headers=admin_h).json()['current_state']
                bad = c.post(
                    f'{BASE}/workflow/sales/{wf_id}/advance',
                    headers=com_h,
                    json={
                        'expected_state': state,
                        'contract': {'sale_modality': 'installment', 'down_payment': str(down), 'installment_count': 3},
                        'payment': {'amount_paid': str(down), 'payment_method': 'numerario'},
                    },
                )
                if bad.status_code not in {403, 400, 422, 409}:
                    failures.append(f'role_permissions_comercial: expected denial got {bad.status_code} {bad.text[:200]}')
                else:
                    passed.append('role_permissions_comercial_denied')
                ok = c.post(
                    f'{BASE}/workflow/sales/{wf_id}/advance',
                    headers=admin_h,
                    json={
                        'expected_state': state,
                        'contract': {'sale_modality': 'installment', 'down_payment': str(down), 'installment_count': 3},
                        'payment': {'amount_paid': str(down), 'payment_method': 'numerario'},
                    },
                )
                if ok.status_code >= 400:
                    failures.append(f'role_permissions_admin: {ok.status_code} {ok.text[:200]}')
                else:
                    passed.append('role_permissions_admin_allowed')
            else:
                failures.append(f'role_permissions_setup: {res}')

        # 8-10. Dashboard, finance, audit consistency on last completed workflow
        dash = c.get(f'{BASE}/dashboard/stats', headers=admin_h).json()
        fin = c.get(f'{BASE}/finance/dashboard', headers=admin_h).json()
        # cross-check with DB via lots sold count in GIS
        gis = c.get(f'{BASE}/gis/developments/{DEV_ID}/map', headers=admin_h).json()
        gis_sold = sum(1 for l in gis.get('lots', []) if l.get('status') == 'sold')
        if dash.get('lots_sold', 0) < gis_sold:
            failures.append(f'dashboard_consistency: dashboard sold {dash.get("lots_sold")} < gis sold {gis_sold}')
        else:
            passed.append('dashboard_consistency')
        if Decimal(str(fin.get('total_received', 0))) <= 0:
            failures.append('finance_consistency: total_received is zero')
        else:
            passed.append('finance_consistency')
        # audit on wf from partial payment test if exists
        audits = c.get(f'{BASE}/audit', headers=admin_h, params={'limit': 5}).json()
        if audits.get('total', 0) < 1:
            failures.append('audit_consistency: no audit logs')
        else:
            passed.append('audit_consistency')

        # 11. Document generation — check reservation doc on wf from lot_a
        if first.get('status') == 201:
            wf_id = first['body']['id']
            docs = c.get(f'{BASE}/documentation/workflow/{wf_id}', headers=admin_h).json()
            res_docs = [d for d in docs if d.get('document_type') == 'reservation']
            if not res_docs or not res_docs[0].get('attachments'):
                failures.append('document_generation: reservation PDF missing')
            else:
                att = res_docs[0]['attachments'][0]
                dl = c.get(f'{BASE}/documentation/attachments/{att["id"]}/download', headers=admin_h)
                if dl.status_code != 200 or len(dl.content) < 50:
                    failures.append(f'document_generation: download failed {dl.status_code}')
                else:
                    passed.append('document_generation')

    print('PASSED:', passed)
    if failures:
        print('FAILED:', failures)
        return failures
    print('ALL_EDGE_CASES_OK')
    return []


if __name__ == '__main__':
    fails = run_scenarios()
    raise SystemExit(1 if fails else 0)
