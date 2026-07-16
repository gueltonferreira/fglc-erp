#!/usr/bin/env python3
"""Production gate — complete Sales → Cashier Finance Task workflow (10 steps).

Exit 0 only when every step PASSes without manual intervention.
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


class FinanceTaskWorkflowGate:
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

    def finish(self) -> int:
        fails = [s for s in self.steps if not s[2]]
        print()
        print('=== FINANCE TASK WORKFLOW ===')
        for n, name, ok, detail in self.steps:
            print(f'{"PASS" if ok else "FAIL"} step {n:02d} {name} — {detail[:140]}')
        print(
            f'Result: {"PASS" if not fails else "FAIL"} '
            f'({len(self.steps) - len(fails)}/{len(self.steps)})'
        )
        print('PROOF', json.dumps(self.proof, default=str))
        return 0 if not fails else 1

    def run(self) -> int:
        health = self.client.get(f'{BASE}/health').json()
        if health.get('tenant') != 'fglc':
            self.step(0, 'health', False, str(health))
            return self.finish()

        openapi = self.client.get(f'{BASE}/openapi.json').json()
        paths = openapi.get('paths') or {}
        surface_ok = (
            '/api/v1/finance-tasks' in paths
            and '/api/v1/notifications' in paths
            and any(p.endswith('/entrada-handoff') for p in paths)
        )
        if not surface_ok:
            self.step(0, 'api_surface', False, f'base={BASE} paths incomplete')
            return self.finish()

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
            self.step(1, 'commercial_receive_entry_stage', False, 'no available lots')
            return self.finish()

        lot = items[0]
        price = Decimal(str(lot.get('price') or '100000'))
        down = (price * Decimal('0.30')).quantize(Decimal('0.01'))

        # 1 — Commercial reaches Receive Entry (reservation)
        c, wf = self.req(
            'POST',
            '/workflow/sales/reserve-from-lot',
            role='comercial',
            json_body={
                'lot_id': lot['id'],
                'full_name': f'FT Gate {self.sfx}',
                'phone': '+258841777002',
                'email': f'ftgate.{self.sfx}@example.com',
            },
        )
        wf_id = (wf or {}).get('id')
        state = (wf or {}).get('current_state')
        self.proof.update(
            {
                'wf_id': wf_id,
                'lot_id': lot['id'],
                'reference': (wf or {}).get('reference_number'),
            }
        )
        self.step(
            1,
            'commercial_receive_entry_stage',
            c in {200, 201} and state == 'reservation' and bool(wf_id),
            f'{c} state={state} ref={(wf or {}).get("reference_number")}',
        )
        if not wf_id:
            return self.finish()

        # 2 — System creates Finance Task
        c2, handoff = self.req(
            'POST',
            f'/workflow/sales/{wf_id}/entrada-handoff',
            role='comercial',
            json_body={
                'expected_state': 'reservation',
                'contract': {
                    'sale_modality': 'installment',
                    'down_payment': str(down),
                    'installment_count': 2,
                },
            },
        )
        task_code = (handoff or {}).get('task_code') if isinstance(handoff, dict) else None
        task_id = (handoff or {}).get('id') if isinstance(handoff, dict) else None
        self.proof['task_code'] = task_code
        self.proof['task_id'] = task_id
        self.step(
            2,
            'system_creates_finance_task',
            c2 in {200, 201}
            and bool(task_code)
            and str(task_code).startswith('ENT-')
            and (handoff or {}).get('status') == 'pending'
            and (handoff or {}).get('responsible_department') == 'caixa',
            f'{c2} code={task_code} status={(handoff or {}).get("status")} '
            f'dept={(handoff or {}).get("responsible_department")}',
        )
        if not task_id:
            return self.finish()

        # 3 — Finance Task appears in Cashier queue
        cq, queue = self.req(
            'GET',
            '/finance-tasks',
            role='caixa',
            params={'status': 'pending', 'limit': 100},
        )
        q_items = (queue or {}).get('items') or [] if isinstance(queue, dict) else []
        in_queue = any(t.get('task_code') == task_code for t in q_items)
        self.step(
            3,
            'task_in_cashier_queue',
            cq == 200 and in_queue,
            f'cq={cq} total={(queue or {}).get("total")} found={in_queue}',
        )

        # 4 — Cashier locates task
        c4, found = self.req('GET', f'/finance-tasks/by-code/{task_code}', role='caixa')
        self.step(
            4,
            'cashier_locates_task',
            c4 == 200
            and (found or {}).get('id') == task_id
            and (found or {}).get('status') == 'pending',
            f'{c4} id={(found or {}).get("id")} amount={(found or {}).get("expected_amount")}',
        )

        _, fin_b = self.req('GET', '/finance/dashboard', role='admin')
        recv_b = Decimal(str((fin_b or {}).get('total_received') or 0))

        # 5 — Cashier registers payment
        c5, conf = self.req(
            'POST',
            f'/finance-tasks/{task_id}/confirm',
            role='caixa',
            json_body={
                'payment': {
                    'amount_paid': str(down),
                    'payment_method': 'transferencia',
                },
                'notes': 'Finance Task production gate',
            },
        )
        conf_task = (conf or {}).get('task') if isinstance(conf, dict) else {}
        adv = (conf or {}).get('advance') if isinstance(conf, dict) else {}
        payment_id = conf_task.get('payment_id') if isinstance(conf_task, dict) else None
        receipt_id = conf_task.get('receipt_id') if isinstance(conf_task, dict) else None
        new_state = ((adv or {}).get('workflow') or {}).get('current_state')
        self.proof['payment_id'] = payment_id
        self.proof['receipt_id'] = receipt_id
        self.step(
            5,
            'cashier_registers_payment',
            c5 in {200, 201}
            and conf_task.get('status') == 'completed'
            and bool(payment_id),
            f'{c5} status={conf_task.get("status")} payment_id={payment_id}',
        )

        # 6 — Receipt generated
        _, contract = self.req('GET', f'/sales/{wf_id}/contract', role='admin')
        cnum = (contract or {}).get('contract_number')
        self.proof['contract_number'] = cnum
        receipt_ok = False
        receipt_number = None
        if receipt_id:
            cg, g = self.req('GET', f'/receipts/{receipt_id}', role='admin')
            receipt_ok = cg == 200 and isinstance(g, dict)
            receipt_number = (g or {}).get('receipt_number') if receipt_ok else None
        if not receipt_ok:
            _, receipts = self.req('GET', '/receipts?limit=50', role='admin')
            r_items = [
                r
                for r in ((receipts or {}).get('items') or [])
                if r.get('contract_number') == cnum
            ]
            receipt_ok = len(r_items) >= 1
            receipt_number = r_items[0].get('receipt_number') if r_items else None
        self.proof['receipt_number'] = receipt_number
        self.step(
            6,
            'receipt_generated',
            receipt_ok and bool(receipt_number),
            f'receipt_id={receipt_id} number={receipt_number}',
        )

        # 7 — Financial movement created (paid line + dashboard + event via engine)
        _, contract2 = self.req('GET', f'/sales/{wf_id}/contract', role='admin')
        paid_payments = [
            p
            for p in ((contract2 or {}).get('payments') or [])
            if p.get('status') == 'paid'
        ]
        _, fin_a = self.req('GET', '/finance/dashboard', role='admin')
        recv_a = Decimal(str((fin_a or {}).get('total_received') or 0))
        contract_id = (contract2 or {}).get('id')
        receivables_ok = False
        if contract_id:
            crec, receivables = self.req(
                'GET',
                f'/finance/contracts/{contract_id}/receivables',
                role='admin',
            )
            receivables_ok = crec == 200 and isinstance(receivables, list)
        mov_ok = (
            bool(payment_id)
            and len(paid_payments) >= 1
            and recv_a >= recv_b + down - Decimal('0.01')
            and receivables_ok
        )
        self.step(
            7,
            'financial_movement_created',
            mov_ok,
            f'recv {recv_b}→{recv_a} paid={len(paid_payments)} receivables_ok={receivables_ok}',
        )

        # 8 — Audit written
        _, audit_ft = self.req(
            'GET',
            '/audit',
            role='admin',
            params={'entity_id': str(task_id), 'limit': 50},
        )
        ft_items = (audit_ft or {}).get('items') or [] if isinstance(audit_ft, dict) else []
        has_create = any(i.get('action') == 'finance_task.create' for i in ft_items)
        has_confirm = any(i.get('action') == 'finance_task.confirm' for i in ft_items)
        if not (has_create and has_confirm):
            _, audit_all = self.req('GET', '/audit', role='admin', params={'limit': 120})
            all_items = (audit_all or {}).get('items') or []
            related = [
                i
                for i in all_items
                if str(i.get('entity_id')) == str(task_id)
                or str(i.get('action', '')).startswith('finance_task')
            ]
            has_create = has_create or any(
                i.get('action') == 'finance_task.create' for i in related
            )
            has_confirm = has_confirm or any(
                i.get('action') == 'finance_task.confirm' for i in related
            )
            ft_items = related or ft_items
        self.step(
            8,
            'audit_written',
            has_create and has_confirm,
            f'create={has_create} confirm={has_confirm} n={len(ft_items)}',
        )

        # 9 — Workflow advances
        c9, w9 = self.req('GET', f'/workflow/sales/{wf_id}', role='comercial')
        st9 = (w9 or {}).get('current_state')
        self.step(
            9,
            'workflow_advances',
            c9 == 200 and st9 == 'entrada_recebida' and new_state == 'entrada_recebida',
            f'state={st9} confirm_state={new_state}',
        )

        # 10 — Commercial receives notification
        cn, nb = self.req(
            'GET',
            f'/notifications?entity_id={wf_id}&limit=50',
            role='comercial',
        )
        items = (nb or {}).get('items') or [] if isinstance(nb, dict) else []
        match = [
            n
            for n in items
            if 'Entrada confirmada' in (n.get('title') or '')
            or str(task_code) in (n.get('body') or '')
            or (n.get('metadata') or {}).get('task_code') == task_code
            or (n.get('metadata') or {}).get('finance_task_id') == str(task_id)
        ]
        if not match:
            cn, nb = self.req('GET', '/notifications?limit=80', role='comercial')
            items = (nb or {}).get('items') or [] if isinstance(nb, dict) else []
            match = [
                n
                for n in items
                if 'Entrada confirmada' in (n.get('title') or '')
                or str(task_code) in (n.get('body') or '')
                or (n.get('metadata') or {}).get('task_code') == task_code
                or (n.get('metadata') or {}).get('finance_task_id') == str(task_id)
            ]
        self.step(
            10,
            'commercial_notification',
            cn == 200 and len(match) >= 1,
            f'inbox={len(items)} match={len(match)} titles={[m.get("title") for m in match][:3]}',
        )

        return self.finish()


if __name__ == '__main__':
    runner = FinanceTaskWorkflowGate()
    try:
        raise SystemExit(runner.run())
    finally:
        runner.close()
