#!/usr/bin/env python3
"""RC1 Phase 5 — Installment Payments production gate.

Validates payment plan → in_payment → partial/full installments → paid_off
via Caixa, with Comercial RBAC blocked on financial payment registration.
Exit 0 only when every step PASSes.
"""

from __future__ import annotations

import json
import os
import sys
import uuid
from decimal import Decimal
from typing import Any

import httpx

BASE = os.environ.get('LOT_SALE_API_BASE', 'http://127.0.0.1:8000').rstrip('/')
API = f'{BASE}/api/v1'


class InstallmentPaymentsGate:
    def __init__(self) -> None:
        self.client = httpx.Client(timeout=120.0, headers={'X-Tenant-Slug': 'fglc'})
        self.tokens: dict[str, str] = {}
        self.steps: list[tuple[int, str, bool, str]] = []
        self.sfx = uuid.uuid4().hex[:8]
        self.proof: dict[str, Any] = {}

    def close(self) -> None:
        self.client.close()

    def step(self, n: int, name: str, ok: bool, detail: str = '') -> None:
        self.steps.append((n, name, ok, detail[:900]))
        print(('PASS' if ok else 'FAIL'), f'{n:02d}', name, '—', detail[:180])

    def login(self, role: str, email: str, password: str) -> bool:
        r = self.client.post(
            f'{API}/auth/login',
            headers={'Content-Type': 'application/json', 'X-Tenant-Slug': 'fglc'},
            json={'email': email, 'password': password},
        )
        body = r.json() if r.content else {}
        ok = r.status_code == 200 and 'access_token' in body
        if ok:
            self.tokens[role] = body['access_token']
        return ok

    def h(self, role: str) -> dict[str, str]:
        return {
            'X-Tenant-Slug': 'fglc',
            'Authorization': f'Bearer {self.tokens[role]}',
            'Content-Type': 'application/json',
        }

    def req(
        self,
        method: str,
        path: str,
        *,
        role: str = 'admin',
        json_body: Any = None,
        params: dict | None = None,
    ) -> tuple[int, Any]:
        r = self.client.request(
            method,
            f'{API}{path}',
            headers=self.h(role),
            json=json_body,
            params=params,
        )
        try:
            body = r.json() if r.content else None
        except Exception:
            body = r.text[:400]
        return r.status_code, body

    def state(self, wf_id: str) -> str | None:
        _, body = self.req('GET', f'/workflow/sales/{wf_id}', role='admin')
        return (body or {}).get('current_state') if isinstance(body, dict) else None

    def advance(
        self, wf_id: str, extra: dict | None = None, *, role: str = 'caixa'
    ) -> tuple[int, Any]:
        body: dict[str, Any] = {'expected_state': self.state(wf_id)}
        if extra:
            body.update(extra)
        return self.req(
            'POST', f'/workflow/sales/{wf_id}/advance', role=role, json_body=body
        )

    def finish(self) -> int:
        fails = [s for s in self.steps if not s[2]]
        print()
        print('=== INSTALLMENT PAYMENTS GATE (Phase 5) ===')
        for n, name, ok, detail in self.steps:
            print(f'{"PASS" if ok else "FAIL"} step {n:02d} {name} — {detail[:140]}')
        print(
            f'Result: {"PASS" if not fails else "FAIL"} '
            f'({len(self.steps) - len(fails)}/{len(self.steps)})'
        )
        print('PROOF', json.dumps(self.proof, default=str))
        return 0 if not fails else 1

    def run(self) -> int:
        if not (
            self.login('comercial', 'comercial@fglc.com', 'Comercial@123')
            and self.login('caixa', 'caixa@fglc.com', 'Caixa@123')
            and self.login('admin', 'admin@fglc.com', 'Admin@123')
        ):
            self.step(0, 'auth', False, 'demo login failed')
            return self.finish()

        _, lots = self.req('GET', '/lots?limit=40&status=available', role='comercial')
        items = (lots or {}).get('items') or []
        if not items:
            self.step(1, 'setup_reservation', False, 'no available lots')
            return self.finish()

        lot = items[0]
        price = Decimal(str(lot.get('price') or '100000'))
        down = (price * Decimal('0.30')).quantize(Decimal('0.01'))
        installment_count = 3

        c, wf = self.req(
            'POST',
            '/workflow/sales/reserve-from-lot',
            role='comercial',
            json_body={
                'lot_id': lot['id'],
                'full_name': f'Inst Pay {self.sfx}',
                'phone': '+258841888003',
                'email': f'instpay.{self.sfx}@example.com',
            },
        )
        wf_id = (wf or {}).get('id')
        self.proof.update({'wf_id': wf_id, 'lot_id': lot['id']})
        self.step(
            1,
            'setup_reservation',
            c in {200, 201} and (wf or {}).get('current_state') == 'reservation',
            f'{c} state={(wf or {}).get("current_state")}',
        )
        if not wf_id:
            return self.finish()

        c2, handoff = self.req(
            'POST',
            f'/workflow/sales/{wf_id}/entrada-handoff',
            role='comercial',
            json_body={
                'expected_state': 'reservation',
                'contract': {
                    'sale_modality': 'installment',
                    'down_payment': str(down),
                    'installment_count': installment_count,
                },
            },
        )
        task_id = (handoff or {}).get('id')
        self.step(
            2,
            'entrada_finance_task',
            c2 in {200, 201} and bool(task_id),
            f'code={(handoff or {}).get("task_code")}',
        )
        if not task_id:
            return self.finish()

        c3, conf = self.req(
            'POST',
            f'/finance-tasks/{task_id}/confirm',
            role='caixa',
            json_body={
                'payment': {
                    'amount_paid': str(down),
                    'payment_method': 'transferencia',
                },
            },
        )
        st3 = self.state(wf_id)
        self.step(
            3,
            'entrada_confirmed',
            c3 in {200, 201} and st3 == 'entrada_recebida',
            f'{c3} state={st3}',
        )

        for _ in range(3):
            st = self.state(wf_id)
            if st in {'contract_signed', 'payment_plan', 'in_payment'}:
                break
            self.advance(wf_id, role='caixa')

        st = self.state(wf_id)
        if st == 'entrada_recebida':
            self.advance(wf_id, role='caixa')
            st = self.state(wf_id)
        if st == 'contract_signed':
            self.advance(wf_id, role='caixa')
            st = self.state(wf_id)
        if st == 'payment_plan':
            self.advance(wf_id, role='caixa')
            st = self.state(wf_id)

        _, contract = self.req('GET', f'/sales/{wf_id}/contract', role='admin')
        pending_inst = [
            p
            for p in ((contract or {}).get('payments') or [])
            if p.get('status') == 'pending' and p.get('installment_number') is not None
        ]
        self.proof['contract_number'] = (contract or {}).get('contract_number')
        self.step(
            4,
            'payment_plan_in_payment',
            st == 'in_payment' and len(pending_inst) == installment_count,
            f'state={st} pending_installments={len(pending_inst)}',
        )
        if st != 'in_payment' or not pending_inst:
            return self.finish()

        first = pending_inst[0]
        partial = (Decimal(str(first['amount_due'])) / 2).quantize(Decimal('0.01'))
        c_blk, blk = self.advance(
            wf_id,
            {
                'payment': {
                    'amount_paid': str(partial),
                    'payment_method': 'numerario',
                }
            },
            role='comercial',
        )
        self.step(
            5,
            'comercial_payment_blocked',
            c_blk == 422 and 'permiss' in str(blk).lower(),
            f'{c_blk} {blk}',
        )

        _, dash_b = self.req('GET', '/dashboard/stats', role='admin')
        sold_b = (dash_b or {}).get('lots_sold') or (dash_b or {}).get('sold_lots')

        c6, part = self.advance(
            wf_id,
            {
                'payment': {
                    'amount_paid': str(partial),
                    'payment_method': 'numerario',
                }
            },
            role='caixa',
        )
        _, contract2 = self.req('GET', f'/sales/{wf_id}/contract', role='admin')
        p1 = next(
            (
                p
                for p in ((contract2 or {}).get('payments') or [])
                if p.get('installment_number') == 1
            ),
            {},
        )
        self.step(
            6,
            'caixa_partial_installment',
            c6 in {200, 201} and p1.get('status') == 'partial',
            f'{c6} status={p1.get("status")} paid={p1.get("amount_paid")}',
        )

        owed1 = Decimal(str(p1.get('amount_due') or 0)) - Decimal(str(p1.get('amount_paid') or 0))
        c7, _ = self.advance(
            wf_id,
            {
                'payment': {
                    'amount_paid': str(owed1),
                    'payment_method': 'numerario',
                }
            },
            role='caixa',
        )
        _, contract3 = self.req('GET', f'/sales/{wf_id}/contract', role='admin')
        p1b = next(
            (
                p
                for p in ((contract3 or {}).get('payments') or [])
                if p.get('installment_number') == 1
            ),
            {},
        )
        self.step(
            7,
            'caixa_complete_installment_one',
            c7 in {200, 201} and p1b.get('status') == 'paid',
            f'status={p1b.get("status")}',
        )

        guard = 0
        while guard < 10 and self.state(wf_id) != 'paid_off':
            guard += 1
            _, contract_n = self.req('GET', f'/sales/{wf_id}/contract', role='caixa')
            pending = [
                p
                for p in ((contract_n or {}).get('payments') or [])
                if p.get('status') in {'pending', 'partial'}
                and p.get('installment_number') is not None
            ]
            if pending:
                p = pending[0]
                owed = Decimal(str(p.get('amount_due') or 0)) - Decimal(
                    str(p.get('amount_paid') or 0)
                )
                self.advance(
                    wf_id,
                    {
                        'payment': {
                            'amount_paid': str(owed),
                            'payment_method': 'transferencia',
                        }
                    },
                    role='caixa',
                )
            else:
                self.advance(wf_id, role='caixa')

        st_final = self.state(wf_id)
        _, contract_f = self.req('GET', f'/sales/{wf_id}/contract', role='admin')
        all_paid = all(
            p.get('status') == 'paid'
            for p in ((contract_f or {}).get('payments') or [])
            if p.get('installment_number') is not None
        )
        self.step(
            8,
            'all_installments_paid_off',
            st_final == 'paid_off' and all_paid,
            f'state={st_final} all_installments_paid={all_paid}',
        )

        cnum = self.proof.get('contract_number')
        _, receipts = self.req('GET', '/receipts?limit=80', role='admin')
        r_items = [
            r
            for r in ((receipts or {}).get('items') or [])
            if r.get('contract_number') == cnum and r.get('status') != 'cancelled'
        ]
        min_receipts = 1 + installment_count  # entrada + installments
        self.proof['receipt_count'] = len(r_items)
        self.step(
            9,
            'receipt_per_payment',
            len(r_items) >= min_receipts,
            f'count={len(r_items)} need>={min_receipts}',
        )

        _, dash_a = self.req('GET', '/dashboard/stats', role='admin')
        sold_a = (dash_a or {}).get('lots_sold') or (dash_a or {}).get('sold_lots')
        dash_ok = sold_a is not None and (sold_b is None or sold_a >= sold_b)
        self.step(
            10,
            'dashboard_updated',
            dash_ok,
            f'sold {sold_b}→{sold_a}',
        )

        contract_id = (contract_f or {}).get('id')
        _, audit = self.req(
            'GET',
            '/audit',
            role='admin',
            params={'entity_name': 'payment', 'limit': 80},
        )
        pay_audits = [
            i
            for i in ((audit or {}).get('items') or [])
            if i.get('action') in {'payment.pay', 'payment.register'}
        ]
        self.step(
            11,
            'payment_audit_trail',
            len(pay_audits) >= installment_count,
            f'payment_audit_entries={len(pay_audits)}',
        )

        if contract_id:
            _, fin = self.req('GET', '/finance/dashboard', role='admin')
            recv = Decimal(str((fin or {}).get('total_received') or 0))
            self.step(
                12,
                'finance_dashboard_reflects_payments',
                recv > 0,
                f'total_received={recv}',
            )
        else:
            self.step(12, 'finance_dashboard_reflects_payments', False, 'no contract_id')

        return self.finish()


if __name__ == '__main__':
    runner = InstallmentPaymentsGate()
    try:
        raise SystemExit(runner.run())
    finally:
        runner.close()
