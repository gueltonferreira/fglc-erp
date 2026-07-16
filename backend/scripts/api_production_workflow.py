"""Prova de produção via HTTP API — espelha o caminho do frontend.

Uso:
  cd backend && PYTHONPATH=. .venv/bin/python scripts/api_production_workflow.py [lot_id]
"""

from __future__ import annotations

import json
import sys
import time
from decimal import Decimal
from pathlib import Path
from uuid import UUID

import httpx

BASE = 'http://127.0.0.1:8000/api/v1'
DEV_ID = '1ec1abe6-9c98-4140-82e8-ffd1b81e9769'
DEFAULT_LOT = 'd7daa78f-f603-483b-acb7-7af2559a5c3b'  # Q01-008


def login(client: httpx.Client) -> str:
    r = client.post(f'{BASE}/auth/login', json={'email': 'admin@fglc.com', 'password': 'Admin@123'})
    r.raise_for_status()
    return r.json()['access_token']


def auth_headers(token: str) -> dict[str, str]:
    return {'Authorization': f'Bearer {token}'}


def main() -> int:
    lot_id = sys.argv[1] if len(sys.argv) > 1 else DEFAULT_LOT
    errors: list[str] = []
    proof: dict[str, object] = {'lot_id': lot_id}

    with httpx.Client(timeout=60.0) as client:
        token = login(client)
        h = auth_headers(token)

        lot = client.get(f'{BASE}/lots/{lot_id}', headers=h).json()
        proof['lot_number'] = lot.get('lot_number')
        proof['lot_status_before'] = lot.get('status')
        if lot.get('status') != 'available':
            print(f'BLOCKER: lote {lot.get("lot_number")} não está available ({lot.get("status")})')
            return 1

        dash_before = client.get(f'{BASE}/dashboard/stats', headers=h).json()
        fin_before = client.get(f'{BASE}/finance/dashboard', headers=h).json()
        proof['dashboard_sold_before'] = dash_before.get('lots_sold')
        proof['finance_received_before'] = fin_before.get('total_received')

        suffix = int(time.time()) % 100000
        wf = client.post(
            f'{BASE}/workflow/sales/reserve-from-lot',
            headers=h,
            json={
                'lot_id': lot_id,
                'full_name': f'API Proof Client {suffix}',
                'phone': '+258841000000',
                'email': f'api.proof.{suffix}@example.com',
                'notes': 'API production workflow proof',
            },
        )
        if wf.status_code != 201:
            print('BLOCKER: reserve-from-lot', wf.status_code, wf.text)
            return 1
        workflow = wf.json()
        wf_id = workflow['id']
        proof.update(
            {
                'workflow_id': wf_id,
                'workflow_ref': workflow['reference_number'],
                'client_id': workflow.get('client_id'),
                'lead_id': workflow.get('lead_id'),
            }
        )

        lot_after = client.get(f'{BASE}/lots/{lot_id}', headers=h).json()
        if lot_after.get('status') != 'reserved':
            errors.append(f'Lote deveria estar reserved, obteve {lot_after.get("status")}')

        sale = client.get(f'{BASE}/sales/{wf_id}', headers=h).json()
        reservation = sale.get('reservation') or {}
        proof['reservation_id'] = reservation.get('id')
        proof['reservation_number'] = reservation.get('reservation_number')

        docs = client.get(f'{BASE}/documentation/workflow/{wf_id}', headers=h).json()
        res_docs = [d for d in docs if d.get('document_type') == 'reservation']
        if not res_docs:
            errors.append('PDF de reserva não registado')

        price = Decimal(str(lot.get('price') or '0'))
        down = (price * Decimal('0.30')).quantize(Decimal('0.01'))

        def advance(payload: dict | None = None) -> dict:
            body = {'expected_state': client.get(f'{BASE}/workflow/sales/{wf_id}', headers=h).json()['current_state']}
            if payload:
                body.update(payload)
            r = client.post(f'{BASE}/workflow/sales/{wf_id}/advance', headers=h, json=body)
            if r.status_code >= 400:
                raise RuntimeError(f'advance failed {r.status_code}: {r.text}')
            return r.json()

        advance(
            {
                'contract': {
                    'sale_modality': 'installment',
                    'down_payment': str(down),
                    'installment_count': 3,
                },
                'payment': {'amount_paid': str(down), 'payment_method': 'numerario'},
            }
        )

        for _ in range(3):
            state = client.get(f'{BASE}/workflow/sales/{wf_id}', headers=h).json()['current_state']
            if state in {'in_payment', 'paid_off'}:
                break
            advance()

        contract = client.get(f'{BASE}/sales/{wf_id}/contract', headers=h).json()
        proof['contract_id'] = contract.get('id')
        proof['contract_number'] = contract.get('contract_number')

        pending = [p for p in contract.get('payments', []) if p.get('status') == 'pending']
        guard = 0
        while pending and guard < 20:
            guard += 1
            p = pending[0]
            result = advance({'payment': {'amount_paid': str(p['amount_due']), 'payment_method': 'numerario'}})
            state = result['workflow']['current_state']
            contract = client.get(f'{BASE}/sales/{wf_id}/contract', headers=h).json()
            pending = [x for x in contract.get('payments', []) if x.get('status') == 'pending']
            if state == 'paid_off':
                break

        lot_sold = client.get(f'{BASE}/lots/{lot_id}', headers=h).json()
        if lot_sold.get('status') != 'sold':
            errors.append(f'Lote deveria estar sold, obteve {lot_sold.get("status")}')

        state = client.get(f'{BASE}/workflow/sales/{wf_id}', headers=h).json()['current_state']
        if state == 'paid_off':
            advance()
            state = client.get(f'{BASE}/workflow/sales/{wf_id}', headers=h).json()['current_state']
        if state == 'lot_delivered':
            advance()
            state = client.get(f'{BASE}/workflow/sales/{wf_id}', headers=h).json()['current_state']
        if state == 'documentation':
            pdf = b'%PDF-1.4 API proof delivery act'
            files = {'file': ('delivery.pdf', pdf, 'application/pdf')}
            data = {
                'document_type': 'delivery_act',
                'issued_at': '2026-07-14',
                'reference_number': f'DEL-API-{suffix}',
                'notes': 'API proof delivery act',
            }
            reg = client.post(
                f'{BASE}/documentation/workflow/{wf_id}/register',
                headers=h,
                data=data,
                files=files,
            )
            if reg.status_code not in {200, 201}:
                errors.append(f'documentation register failed: {reg.status_code} {reg.text}')
            else:
                advance()
            state = client.get(f'{BASE}/workflow/sales/{wf_id}', headers=h).json()['current_state']

        if state != 'completed':
            errors.append(f'Estado final esperado completed, obteve {state}')
        proof['final_state'] = state

        gis = client.get(f'{BASE}/gis/developments/{DEV_ID}/map', headers=h).json()
        gis_lot = next((x for x in gis.get('lots', []) if x.get('id') == lot_id), None)
        if not gis_lot or gis_lot.get('status') != 'sold':
            errors.append(f'GIS status esperado sold, obteve {gis_lot.get("status") if gis_lot else None}')
        proof['gis_status'] = gis_lot.get('status') if gis_lot else None

        dash_after = client.get(f'{BASE}/dashboard/stats', headers=h).json()
        fin_after = client.get(f'{BASE}/finance/dashboard', headers=h).json()
        if dash_after.get('lots_sold', 0) < dash_before.get('lots_sold', 0) + 1:
            errors.append('Dashboard lots_sold não incrementou')
        if Decimal(str(fin_after.get('total_received', 0))) <= Decimal(str(fin_before.get('total_received', 0))):
            errors.append('Finance total_received não aumentou')
        proof['dashboard_sold_after'] = dash_after.get('lots_sold')
        proof['finance_received_after'] = fin_after.get('total_received')

        receipts = client.get(f'{BASE}/receipts/', headers=h).json()
        receipt_items = receipts.get('items', [])
        wf_receipts = [r for r in receipt_items if r.get('contract_number') == contract.get('contract_number')]
        proof['receipt_count'] = len(wf_receipts)
        if wf_receipts:
            proof['receipt_ids'] = [r['id'] for r in wf_receipts]
            proof['receipt_numbers'] = [r['receipt_number'] for r in wf_receipts]
        if not wf_receipts:
            errors.append('Nenhum recibo encontrado para o contrato')

        audit = client.get(f'{BASE}/audit', headers=h, params={'entity_id': wf_id, 'limit': 100}).json()
        proof['audit_events'] = audit.get('total', 0)
        if audit.get('total', 0) < 5:
            errors.append(f'Auditoria insuficiente: {audit.get("total")}')

        uploads = Path(__file__).resolve().parents[1] / 'uploads' / 'receipts'
        if wf_receipts:
            missing_pdfs = [
                r['receipt_number']
                for r in wf_receipts
                if not (uploads / f"{r['receipt_number']}.pdf").exists()
            ]
            if missing_pdfs:
                errors.append(f'PDFs em falta: {missing_pdfs}')
            proof['receipt_pdfs_on_disk'] = len(wf_receipts) - len(missing_pdfs)

    if errors:
        print('API_PROOF_FAILED')
        print(json.dumps({'errors': errors, 'proof': proof}, indent=2, default=str))
        return 1

    print('API_PROOF_OK')
    print(json.dumps(proof, indent=2, default=str))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
