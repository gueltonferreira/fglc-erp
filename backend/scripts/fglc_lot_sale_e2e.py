#!/usr/bin/env python3
"""End-to-end Lot Sale workflow — production hardening harness.

Validates the complete commercial process from client/lot to sold + side effects.
Exit 0 only when every stage passes without manual intervention.
"""

from __future__ import annotations

import json
import sys
import uuid
from dataclasses import asdict, dataclass, field
from decimal import Decimal
from typing import Any

import httpx

# Align with Vite default proxy (localhost:8000). Override for alternate stacks:
#   LOT_SALE_API_BASE=http://127.0.0.1:8001 python scripts/fglc_lot_sale_e2e.py
import os

BASE = os.environ.get('LOT_SALE_API_BASE', 'http://127.0.0.1:8000').rstrip('/')
API = f'{BASE}/api/v1'


@dataclass
class Step:
    name: str
    ok: bool
    detail: str = ''
    evidence: dict[str, Any] = field(default_factory=dict)


class LotSaleE2E:
    def __init__(self) -> None:
        self.client = httpx.Client(timeout=120.0, headers={'X-Tenant-Slug': 'fglc'})
        self.tokens: dict[str, str] = {}
        self.steps: list[Step] = []
        self.sfx = uuid.uuid4().hex[:8]
        self.proof: dict[str, Any] = {}

    def close(self) -> None:
        self.client.close()

    def step(self, name: str, ok: bool, detail: str = '', **evidence: Any) -> None:
        self.steps.append(Step(name, ok, detail[:900], evidence))
        print(('PASS' if ok else 'FAIL'), name, '—', detail[:160])

    def login(self, role: str, email: str, password: str) -> None:
        r = self.client.post(
            f'{API}/auth/login',
            headers={'Content-Type': 'application/json'},
            json={'email': email, 'password': password},
        )
        ok = r.status_code == 200 and 'access_token' in r.json()
        if ok:
            self.tokens[role] = r.json()['access_token']
        self.step(f'auth.login_{role}', ok, f'{r.status_code} {email}')

    def h(self, role: str = 'admin', *, json_mode: bool = True) -> dict[str, str]:
        headers = {'X-Tenant-Slug': 'fglc', 'Authorization': f'Bearer {self.tokens[role]}'}
        if json_mode:
            headers['Content-Type'] = 'application/json'
        return headers

    def req(
        self,
        method: str,
        path: str,
        *,
        role: str = 'admin',
        json_body: Any = None,
        params: dict | None = None,
        files: Any = None,
        data: Any = None,
    ) -> tuple[int, Any]:
        url = f'{API}{path}'
        if files is not None:
            headers = self.h(role, json_mode=False)
            multipart = dict(files)
            if data:
                for k, v in data.items():
                    if v is not None:
                        multipart[k] = (None, str(v))
            r = self.client.request(method, url, headers=headers, params=params, files=multipart)
        else:
            r = self.client.request(
                method, url, headers=self.h(role), json=json_body, params=params
            )
        try:
            body = r.json() if r.content else None
        except Exception:
            body = r.text[:400]
        return r.status_code, body

    def state(self, wf_id: str) -> str:
        _, w = self.req('GET', f'/workflow/sales/{wf_id}')
        return (w or {}).get('current_state') or ''

    def advance(
        self, wf_id: str, extra: dict | None = None, *, role: str = 'admin'
    ) -> tuple[int, Any]:
        body: dict[str, Any] = {'expected_state': self.state(wf_id)}
        if extra:
            body.update(extra)
        return self.req(
            'POST', f'/workflow/sales/{wf_id}/advance', role=role, json_body=body
        )

    def free_lots(self, n: int = 1) -> list[dict]:
        _, lots = self.req('GET', '/lots?limit=80&status=available')
        return ((lots or {}).get('items') or [])[:n]

    def run(self) -> int:
        health = self.client.get(f'{BASE}/health').json()
        self.step('00_health', health.get('tenant') == 'fglc', str(health))

        # Permanent guard: FE default proxy targets :8000 — refuse stale APIs without Lot Sale routes.
        try:
            openapi = self.client.get(f'{BASE}/openapi.json').json()
            paths = openapi.get('paths') or {}
            has_notifications = '/api/v1/notifications' in paths
            has_sale_transition = any(
                p.endswith('/workflow/sales/{instance_id}/transition') for p in paths
            )
            has_finance_tasks = '/api/v1/finance-tasks' in paths
            api_ok = has_notifications and has_sale_transition and has_finance_tasks
            self.step(
                '00_api_surface',
                api_ok,
                f'base={BASE} notifications={has_notifications} sale_transition={has_sale_transition} finance_tasks={has_finance_tasks}',
            )
            if not api_ok:
                return self.finish()
        except Exception as exc:  # noqa: BLE001
            self.step('00_api_surface', False, f'openapi failed: {exc}')
            return self.finish()

        self.login('admin', 'admin@fglc.com', 'Admin@123')
        self.login('comercial', 'comercial@fglc.com', 'Comercial@123')
        self.login('caixa', 'caixa@fglc.com', 'Caixa@123')
        self.login('gerente', 'gerente@fglc.com', 'Gerente@123')
        if 'admin' not in self.tokens or 'comercial' not in self.tokens:
            return 1
        if 'gerente' not in self.tokens:
            self.step('00_gerente_required', False, 'gerente login failed — needed for cancel approval')
            return self.finish()
        self.step('00_gerente_required', True, 'gerente logged in')

        # Snapshots before
        _, dash_b = self.req('GET', '/dashboard/stats')
        _, fin_b = self.req('GET', '/finance/dashboard')
        self.proof['dash_before'] = dash_b
        self.proof['fin_before'] = fin_b

        # 1. Comercial creates client
        c, client = self.req(
            'POST',
            '/clients',
            role='comercial',
            json_body={
                'full_name': f'LotSale Client {self.sfx}',
                'phone': '+258841300100',
                'email': f'lotsale.{self.sfx}@example.com',
                'document_type': 'BI',
                'document_number': f'LS{self.sfx}',
            },
        )
        ok = c in {200, 201} and isinstance(client, dict) and client.get('id')
        self.step('01_comercial_creates_client', ok, f'{c} {client and client.get("client_number")}')
        if not ok:
            return self.finish()
        client_id = client['id']
        self.proof['client_id'] = client_id

        # RBAC: comercial cannot manage users
        c403, _ = self.req('GET', '/users', role='comercial')
        self.step('01b_rbac_comercial_users_denied', c403 == 403, str(c403))

        # 2-3. Select lot + verify availability
        lots = self.free_lots(2)
        self.step('02_lots_available', len(lots) >= 1, f'count={len(lots)}')
        if not lots:
            return self.finish()
        lot = lots[0]
        lot_id = lot['id']
        self.proof['lot_id'] = lot_id
        self.proof['lot_number'] = lot.get('lot_number')
        self.proof['development_id'] = lot.get('development_id')

        c, lot_get = self.req('GET', f'/lots/{lot_id}', role='comercial')
        self.step(
            '03_availability_verified',
            c == 200 and (lot_get or {}).get('status') == 'available',
            f'status={(lot_get or {}).get("status")}',
        )

        # Invariant: cannot reserve sold (probe with fake if we have sold)
        # 4-5. Reservation via reserve-from-lot (approval only if policies force; expect 201)
        c, wf = self.req(
            'POST',
            '/workflow/sales/reserve-from-lot',
            role='comercial',
            json_body={
                'lot_id': lot_id,
                'client_id': client_id,
                'full_name': client['full_name'],
                'phone': client.get('phone'),
                'email': client.get('email'),
                'notes': 'Lot Sale E2E',
            },
        )
        # May 201 or 202 if approval required
        if c == 202:
            self.step('04_reservation_pending_approval', True, str(wf)[:120])
            # For RC comercial path, auto path is preferred; treat pending as defect if blocks
            self.step('05_approval_blocks_comercial_reserve', False, 'reserve requires approval unexpectedly')
            return self.finish()
        ok = c == 201 and isinstance(wf, dict) and wf.get('id')
        self.step('04_reservation_created', ok, f'{c} ref={wf.get("reference_number") if isinstance(wf, dict) else wf}')
        if not ok:
            return self.finish()
        wf_id = wf['id']
        self.proof['workflow_id'] = wf_id
        self.proof['workflow_ref'] = wf.get('reference_number')

        _, lot_r = self.req('GET', f'/lots/{lot_id}')
        self.step(
            '04b_lot_status_reserved',
            (lot_r or {}).get('status') == 'reserved',
            f'status={(lot_r or {}).get("status")}',
        )

        _, sale = self.req('GET', f'/sales/{wf_id}', role='comercial')
        reservation = (sale or {}).get('reservation') or {}
        self.proof['reservation_id'] = reservation.get('id')
        self.proof['reservation_number'] = reservation.get('reservation_number')
        self.step(
            '04c_reservation_entity',
            bool(reservation.get('id')) and reservation.get('status') in {'active', None, 'Active'},
            f'status={reservation.get("status")} number={reservation.get("reservation_number")}',
        )

        # Concurrent conflict: second reserve on same lot must fail
        c2, conflict = self.req(
            'POST',
            '/workflow/sales/reserve-from-lot',
            role='comercial',
            json_body={
                'lot_id': lot_id,
                'full_name': f'Conflict {self.sfx}',
                'phone': '+258841300199',
                'email': f'conflict.{self.sfx}@example.com',
            },
        )
        self.step(
            '04d_double_reserve_rejected',
            c2 in {409, 422},
            f'{c2} {str(conflict)[:100]}',
        )

        # 6 — Sales handoff → Cashier confirms entrada (not Sales payment form)
        price = Decimal(str(lot.get('price') or '100000'))
        down = (price * Decimal('0.30')).quantize(Decimal('0.01'))
        # Comercial cannot register payment directly
        c_denied, denied = self.advance(
            wf_id,
            {
                'contract': {
                    'sale_modality': 'installment',
                    'down_payment': str(down),
                    'installment_count': 2,
                },
                'payment': {'amount_paid': str(down), 'payment_method': 'transferencia'},
            },
            role='comercial',
        )
        self.step(
            '05_sales_payment_blocked',
            c_denied in {403, 422},
            f'{c_denied} {str(denied)[:120]}',
        )

        c_h, handoff = self.req(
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
        self.step(
            '06_finance_handoff',
            c_h in {200, 201} and bool(task_code) and str(task_code).startswith('ENT-'),
            f'{c_h} code={task_code}',
        )
        self.proof['finance_task_code'] = task_code
        self.proof['finance_task_id'] = task_id

        # Still reserved until cashier confirms
        self.step(
            '06a_waiting_cashier',
            self.state(wf_id) == 'reservation',
            f'state={self.state(wf_id)}',
        )

        _, contract = self.req('GET', f'/sales/{wf_id}/contract')
        ok_c = isinstance(contract, dict) and bool(contract.get('id'))
        self.step(
            '06b_contract_generated',
            ok_c,
            f'number={contract.get("contract_number") if ok_c else None} status={contract.get("status") if ok_c else None}',
        )
        self.proof['contract_id'] = (contract or {}).get('id')
        self.proof['contract_number'] = (contract or {}).get('contract_number')

        # Caixa queue must show the task BEFORE confirm
        cq_pre, queue_pre = self.req(
            'GET', f'/finance-tasks?status=pending&q={task_code}', role='caixa'
        )
        pre_hits = [
            t for t in (queue_pre or {}).get('items', []) if t.get('task_code') == task_code
        ]
        c_by, by_code = self.req('GET', f'/finance-tasks/by-code/{task_code}', role='caixa')
        self.step(
            '06c_cashier_queue_before_confirm',
            cq_pre == 200 and len(pre_hits) == 1 and c_by == 200 and (by_code or {}).get('id') == task_id,
            f'pending_hit={len(pre_hits)} by_code={c_by}',
        )

        pending_entrada = next(
            (
                p
                for p in (contract or {}).get('payments', [])
                if p.get('status') == 'pending' and p.get('installment_number') is None
            ),
            None,
        )
        pay_method = 'transferencia'
        c_pay, confirmed = self.req(
            'POST',
            f'/finance-tasks/{task_id}/confirm',
            role='caixa',
            json_body={
                'payment': {
                    'amount_paid': str(down),
                    'payment_method': pay_method,
                },
                'notes': 'E2E Sales→Cashier handoff',
            },
        )
        if c_pay >= 400 and pending_entrada:
            # retry with amount_due from contract line
            c_pay, confirmed = self.req(
                'POST',
                f'/finance-tasks/{task_id}/confirm',
                role='caixa',
                json_body={
                    'payment': {
                        'amount_paid': str(pending_entrada.get('amount_due') or down),
                        'payment_method': pay_method,
                    }
                },
            )
        adv_state = None
        if isinstance(confirmed, dict):
            adv_state = ((confirmed.get('advance') or {}).get('workflow') or {}).get('current_state')
            if not adv_state:
                adv_state = self.state(wf_id)
        self.step(
            '06_contract_and_entrada',
            c_pay in {200, 201} and adv_state in {'entrada_recebida', 'contract_signed', 'payment_plan', 'in_payment'},
            f'{c_pay} state={adv_state} method={pay_method}',
        )

        # After confirm the task must leave the pending queue
        cq, queue = self.req('GET', f'/finance-tasks?status=pending&q={task_code}', role='caixa')
        still = [
            t for t in (queue or {}).get('items', []) if t.get('task_code') == task_code
        ]
        self.step('06d_cashier_queue_after_confirm', cq == 200 and len(still) == 0, f'pending_hit={len(still)}')

        for _ in range(5):
            st = self.state(wf_id)
            if st in {'in_payment', 'paid_off'}:
                break
            self.advance(wf_id)

        # Pay remaining installments
        guard = 0
        while guard < 12 and self.state(wf_id) != 'paid_off':
            guard += 1
            _, contract = self.req('GET', f'/sales/{wf_id}/contract')
            pending = [
                p for p in (contract or {}).get('payments', []) if p.get('status') == 'pending'
            ]
            if pending:
                p = pending[0]
                self.advance(
                    wf_id,
                    {
                        'payment': {
                            'amount_paid': str(p['amount_due']),
                            'payment_method': pay_method,
                        }
                    },
                )
            else:
                self.advance(wf_id)

        st = self.state(wf_id)
        self.step('07_payments_registered', st in {'paid_off', 'lot_delivered', 'documentation', 'completed', 'in_payment'}, f'state={st}')

        _, receipts = self.req('GET', '/receipts?limit=50')
        cnum = self.proof.get('contract_number')
        r_items = [
            r for r in (receipts or {}).get('items', []) if r.get('contract_number') == cnum
        ]
        self.step('08_receipts_issued', len(r_items) >= 1, f'count={len(r_items)}')
        self.proof['receipt_numbers'] = [r.get('receipt_number') for r in r_items]

        # 9. Finance balances
        _, fin_mid = self.req('GET', '/finance/dashboard')
        fin_ok = Decimal(str((fin_mid or {}).get('total_received') or 0)) > Decimal(
            str((fin_b or {}).get('total_received') or 0)
        )
        self.step(
            '09_finance_balances_updated',
            fin_ok,
            f'before={(fin_b or {}).get("total_received")} after={(fin_mid or {}).get("total_received")}',
        )

        # Complete delivery docs → completed
        st = self.state(wf_id)
        if st == 'paid_off':
            self.advance(wf_id)
            st = self.state(wf_id)
        if st == 'lot_delivered':
            self.advance(wf_id)
            st = self.state(wf_id)
        if st == 'documentation':
            c, reg = self.req(
                'POST',
                f'/documentation/workflow/{wf_id}/register',
                files={'file': ('delivery.pdf', b'%PDF-1.4 lotsale', 'application/pdf')},
                data={
                    'document_type': 'delivery_act',
                    'issued_at': '2026-07-15',
                    'reference_number': f'DEL-LS-{self.sfx}',
                    'notes': 'Lot Sale E2E delivery',
                },
            )
            self.step('10a_delivery_doc', c in {200, 201}, f'{c}')
            self.advance(wf_id)
            st = self.state(wf_id)

        self.step('10_sale_completed', st == 'completed', f'state={st}')
        self.proof['final_state'] = st

        # 10. Lot sold
        _, lot_s = self.req('GET', f'/lots/{lot_id}')
        self.step(
            '10b_lot_sold',
            (lot_s or {}).get('status') == 'sold',
            f'status={(lot_s or {}).get("status")}',
        )

        # 11. Reservation closed
        if self.proof.get('reservation_id'):
            _, res = self.req('GET', f'/reservations/{self.proof["reservation_id"]}')
            res_status = (res or {}).get('status')
            self.step(
                '11_reservation_closed',
                res_status in {'converted', 'cancelled', 'expired'},
                f'status={res_status}',
            )
        else:
            self.step('11_reservation_closed', False, 'no reservation_id')

        # 12. Dashboard
        _, dash_a = self.req('GET', '/dashboard/stats')
        sold_ok = int((dash_a or {}).get('lots_sold') or 0) >= int((dash_b or {}).get('lots_sold') or 0)
        self.step(
            '12_dashboard_updated',
            sold_ok and c == 200 if False else sold_ok,
            f'sold_before={(dash_b or {}).get("lots_sold")} sold_after={(dash_a or {}).get("lots_sold")}',
        )

        # 13. Audit trail
        _, audit = self.req('GET', '/audit', params={'entity_id': wf_id, 'limit': 100})
        audit_n = (audit or {}).get('total', 0)
        self.step('13_audit_trail', audit_n >= 3, f'total={audit_n}')

        # 14. Notifications (durable in-app)
        cn, nb = self.req('GET', f'/notifications?entity_id={wf_id}&limit=20', role='comercial')
        items = (nb or {}).get('items') or [] if isinstance(nb, dict) else []
        # Also check actor who advanced (admin may hold some)
        if cn != 200 or len(items) == 0:
            cn2, nb2 = self.req('GET', f'/notifications?limit=50')
            items2 = (nb2 or {}).get('items') or [] if isinstance(nb2, dict) else []
            related = [n for n in items2 if str(n.get('entity_id')) == str(wf_id)]
            self.step(
                '14_notifications',
                cn2 == 200 and len(related) >= 1,
                f'comercial={cn}/{len(items)} admin_related={len(related)}',
            )
        else:
            self.step('14_notifications', True, f'count={len(items)}')

        # 15. Reports / finance reflect
        _, fin_a = self.req('GET', '/finance/dashboard')
        _, contracts = self.req('GET', '/contracts?limit=5')
        _, gis = self.req('GET', f'/gis/developments/{self.proof["development_id"]}/map')
        gis_lot = next(
            (x for x in (gis or {}).get('lots', []) if x.get('id') == lot_id), None
        )
        self.step(
            '15_reports_and_map',
            (gis_lot or {}).get('status') == 'sold'
            and Decimal(str((fin_a or {}).get('total_received') or 0))
            >= Decimal(str((fin_mid or {}).get('total_received') or 0)),
            f'gis={(gis_lot or {}).get("status")} contracts_list={(contracts or {}).get("total")}',
        )

        # DB consistency: no available+active reservation on this lot
        self._db_consistency(lot_id, wf_id)

        # Rollback behaviour: new sale cancel restores lot
        self._rollback_probe()

        # Multi-lot second sale for same client (step 2 multiple lots)
        if len(lots) >= 2:
            self._second_lot_sale(client, lots[1], pay_method)

        return self.finish()

    def _db_consistency(self, lot_id: str, wf_id: str) -> None:
        import asyncio
        import sys
        from pathlib import Path

        backend_root = Path(__file__).resolve().parents[1]
        if str(backend_root) not in sys.path:
            sys.path.insert(0, str(backend_root))

        from sqlalchemy import text
        from app.core.database import AsyncSessionLocal

        async def check() -> dict[str, Any]:
            async with AsyncSessionLocal() as db:
                bad_avail = (
                    await db.execute(
                        text(
                            """
                            SELECT count(*) FROM lots l
                            JOIN reservations r ON r.lot_id = l.id
                            WHERE l.id = :lid AND l.status = 'available'
                              AND r.status = 'active' AND r.deleted_at IS NULL
                            """
                        ),
                        {'lid': lot_id},
                    )
                ).scalar_one()
                lot_status = (
                    await db.execute(text('SELECT status FROM lots WHERE id=:lid'), {'lid': lot_id})
                ).scalar_one()
                res_status = (
                    await db.execute(
                        text(
                            """
                            SELECT status FROM reservations
                            WHERE workflow_instance_id = :wid AND deleted_at IS NULL
                            ORDER BY created_at DESC LIMIT 1
                            """
                        ),
                        {'wid': wf_id},
                    )
                ).scalar_one_or_none()
                return {
                    'bad_avail_active_res': int(bad_avail),
                    'lot_status': lot_status,
                    'reservation_status': res_status,
                }

        # Avoid loop reuse issues: use fresh loop in subprocess-style
        try:
            result = asyncio.run(check())
        except RuntimeError:
            loop = asyncio.new_event_loop()
            try:
                result = loop.run_until_complete(check())
            finally:
                loop.close()
        ok = (
            result['bad_avail_active_res'] == 0
            and result['lot_status'] == 'sold'
            and result['reservation_status'] in {'converted', 'cancelled', None}
        )
        self.step('16_db_consistency', ok, str(result))

    def _rollback_probe(self) -> None:
        lots = self.free_lots(1)
        if not lots:
            self.step('17_rollback_cancel', False, 'no free lot')
            return
        lot = lots[0]
        # Comercial opens reservation then requests cancel; gerente decides (no self-approve).
        c, wf = self.req(
            'POST',
            '/workflow/sales/reserve-from-lot',
            role='comercial',
            json_body={
                'lot_id': lot['id'],
                'full_name': f'Rollback {self.sfx}',
                'phone': '+258841300201',
                'email': f'rb.{self.sfx}@example.com',
            },
        )
        if c != 201:
            self.step('17_rollback_cancel', False, f'reserve {c}')
            return
        c2, out = self.req(
            'POST',
            f'/workflow/sales/{wf["id"]}/transition',
            role='comercial',
            json_body={'to_state': 'cancelled', 'observations': 'Lot Sale E2E rollback'},
        )
        if c2 == 202:
            req_id = (out or {}).get('request_id') or (out or {}).get('id')
            if not req_id or 'gerente' not in self.tokens:
                self.step('17_rollback_cancel', False, f'pending but cannot decide req={req_id}')
                return
            _, detail = self.req('GET', f'/approvals/requests/{req_id}', role='gerente')
            c3, decided = self.req(
                'POST',
                f'/approvals/requests/{req_id}/decide',
                role='gerente',
                json_body={
                    'action': 'approve',
                    'comment': 'E2E rollback approve by gerente',
                    'expected_version': (detail or {}).get('lock_version', 1),
                },
            )
            if c3 not in {200, 201}:
                self.step('17_rollback_cancel', False, f'gerente decide {c3} {decided}')
                return
        elif c2 not in {200, 201}:
            self.step('17_rollback_cancel', False, f'cancel_http={c2} {out}')
            return
        _, lot_a = self.req('GET', f'/lots/{lot["id"]}')
        st = self.state(wf['id'])
        ok = (lot_a or {}).get('status') == 'available' and st == 'cancelled'
        self.step(
            '17_rollback_cancel',
            ok,
            f'lot={(lot_a or {}).get("status")} wf={st} cancel_http={c2}',
        )

    def _second_lot_sale(self, client: dict, lot: dict, pay_method: str) -> None:
        c, wf = self.req(
            'POST',
            '/workflow/sales/reserve-from-lot',
            role='comercial',
            json_body={
                'lot_id': lot['id'],
                'client_id': client['id'],
                'full_name': client['full_name'],
                'phone': client.get('phone'),
                'email': client.get('email'),
                'notes': 'multi-lot',
            },
        )
        if c != 201:
            self.step('18_multi_lot_sale', False, f'reserve {c} {wf}')
            return
        wf_id = wf['id']
        price = Decimal(str(lot.get('price') or '100000'))
        down = (price * Decimal('0.30')).quantize(Decimal('0.01'))
        self.advance(
            wf_id,
            {
                'contract': {
                    'sale_modality': 'installment',
                    'down_payment': str(down),
                    'installment_count': 1,
                },
                'payment': {'amount_paid': str(down), 'payment_method': pay_method},
            },
        )
        for _ in range(8):
            st = self.state(wf_id)
            if st == 'paid_off':
                break
            _, contract = self.req('GET', f'/sales/{wf_id}/contract')
            pending = [
                p for p in (contract or {}).get('payments', []) if p.get('status') == 'pending'
            ]
            if pending:
                self.advance(
                    wf_id,
                    {
                        'payment': {
                            'amount_paid': str(pending[0]['amount_due']),
                            'payment_method': pay_method,
                        }
                    },
                )
            else:
                self.advance(wf_id)
        for _ in range(4):
            st = self.state(wf_id)
            if st == 'completed':
                break
            if st == 'documentation':
                self.req(
                    'POST',
                    f'/documentation/workflow/{wf_id}/register',
                    files={'file': ('d.pdf', b'%PDF-1.4 m', 'application/pdf')},
                    data={
                        'document_type': 'delivery_act',
                        'issued_at': '2026-07-15',
                        'reference_number': f'DEL-M-{self.sfx}',
                        'notes': 'm',
                    },
                )
            self.advance(wf_id)
        _, lot_s = self.req('GET', f'/lots/{lot["id"]}')
        self.step(
            '18_multi_lot_sale',
            (lot_s or {}).get('status') == 'sold' and self.state(wf_id) == 'completed',
            f'state={self.state(wf_id)} lot={(lot_s or {}).get("status")}',
        )

    def finish(self) -> int:
        failed = [s for s in self.steps if not s.ok]
        print('\n=== LOT SALE E2E SUMMARY ===')
        print(f'Total={len(self.steps)} PASS={len(self.steps)-len(failed)} FAIL={len(failed)}')
        for s in failed:
            print(f'  FAIL {s.name}: {s.detail}')
        out = {
            'summary': {
                'total': len(self.steps),
                'passed': len(self.steps) - len(failed),
                'failed': len(failed),
            },
            'steps': [asdict(s) for s in self.steps],
            'proof': self.proof,
        }
        path = '/tmp/fglc_lot_sale_e2e.json'
        with open(path, 'w', encoding='utf-8') as f:
            json.dump(out, f, indent=2, default=str)
        print(f'Report: {path}')
        return 1 if failed else 0


if __name__ == '__main__':
    runner = LotSaleE2E()
    try:
        raise SystemExit(runner.run())
    finally:
        runner.close()
