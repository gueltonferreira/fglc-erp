#!/usr/bin/env python3
"""Verificação E2E do módulo GIS (API + reserva + cores).

Uso:
  backend/.venv/bin/python scripts/e2e_gis_verification.py
"""

from __future__ import annotations

import json
import os
import sys
import urllib.error
import urllib.request
from pathlib import Path

API = os.environ.get('API_URL', 'http://localhost:8000/api/v1').rstrip('/')
EMAIL = os.environ.get('ADMIN_EMAIL', 'admin@fglc.com')
PASSWORD = os.environ.get('ADMIN_PASSWORD', 'Admin@123')

RESERVED_FILL = '#eab308'
AVAILABLE_FILL = '#22c55e'


def request(method: str, path: str, token: str | None = None, payload: dict | None = None) -> dict:
    url = f'{API}{path}'
    data = json.dumps(payload).encode() if payload is not None else None
    headers = {'Content-Type': 'application/json'}
    if token:
        headers['Authorization'] = f'Bearer {token}'
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=60) as resp:
            body = resp.read().decode()
            return json.loads(body) if body else {}
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode()
        raise RuntimeError(f'{method} {path} -> {exc.code}: {detail}') from exc


def ok(msg: str) -> None:
    print(f'[e2e-gis] OK — {msg}')


def fail(msg: str) -> None:
    print(f'[e2e-gis] FALHA — {msg}', file=sys.stderr)
    sys.exit(1)


def theme_fill(theme: list[dict], status: str) -> str | None:
    for item in theme:
        if item.get('status') == status:
            return item.get('fill')
    return None


def main() -> None:
    print(f'[e2e-gis] API {API}')

    tokens = request('POST', '/auth/login', payload={'email': EMAIL, 'password': PASSWORD})
    token = tokens['access_token']
    ok('login')

    theme = request('GET', '/gis/theme', token)
    assert theme.get('theme'), 'theme vazio'
    reserved_theme_raw = theme['theme']
    if isinstance(reserved_theme_raw, dict):
        assert reserved_theme_raw['reserved']['fill'] == RESERVED_FILL
        assert reserved_theme_raw['available']['fill'] == AVAILABLE_FILL
    else:
        assert theme_fill(reserved_theme_raw, 'reserved') == RESERVED_FILL
        assert theme_fill(reserved_theme_raw, 'available') == AVAILABLE_FILL
    ok('tema GIS com cores reservado/disponível')

    devs = request('GET', '/developments?limit=1', token)
    if not devs.get('items'):
        fail('nenhum empreendimento')
    dev_id = devs['items'][0]['id']
    ok(f'empreendimento {dev_id}')

    map_data = request('GET', f'/gis/developments/{dev_id}/map', token)
    if map_data.get('lots_with_geometry', 0) < 1:
        lots = request('GET', f'/lots?development_id={dev_id}&limit=1', token)
        lot_id = lots['items'][0]['id']
        payload = {
            'feature_collection': {
                'type': 'FeatureCollection',
                'features': [
                    {
                        'type': 'Feature',
                        'properties': {'lot_id': lot_id},
                        'geometry': {
                            'type': 'Polygon',
                            'coordinates': [
                                [
                                    [32.580, -25.970],
                                    [32.581, -25.970],
                                    [32.581, -25.969],
                                    [32.580, -25.969],
                                    [32.580, -25.970],
                                ]
                            ],
                        },
                    }
                ],
            }
        }
        request('POST', f'/gis/developments/{dev_id}/geometries/geojson', token, payload)
        map_data = request('GET', f'/gis/developments/{dev_id}/map', token)
    if map_data.get('lots_with_geometry', 0) < 1:
        fail('sem polígonos no mapa')
    ok(f"{map_data['lots_with_geometry']} lotes com polígono")

    polygon_lots = [lot for lot in map_data['lots'] if lot.get('polygon_wgs84')]
    if not polygon_lots:
        fail('polygon_wgs84 em falta')
    ok(f'polígonos WGS84 ({len(polygon_lots)} lotes)')

    if not map_data.get('bounds_wgs84') or not map_data.get('map_center'):
        fail('bounds_wgs84 ou map_center em falta')
    ok('bounds e centro do mapa')

    target = next((lot for lot in polygon_lots if lot['status'] == 'available'), None)
    if not target:
        lots = request('GET', f'/lots?development_id={dev_id}&status=available&limit=5', token)
        available = lots.get('items') or []
        if not available:
            fail('nenhum lote disponível para teste de reserva')
        lot_id = available[0]['id']
        base_lng, base_lat = 32.582, -25.968
        payload = {
            'feature_collection': {
                'type': 'FeatureCollection',
                'features': [
                    {
                        'type': 'Feature',
                        'properties': {'lot_id': lot_id},
                        'geometry': {
                            'type': 'Polygon',
                            'coordinates': [
                                [
                                    [base_lng, base_lat],
                                    [base_lng + 0.001, base_lat],
                                    [base_lng + 0.001, base_lat + 0.001],
                                    [base_lng, base_lat + 0.001],
                                    [base_lng, base_lat],
                                ]
                            ],
                        },
                    }
                ],
            }
        }
        request('POST', f'/gis/developments/{dev_id}/geometries/geojson', token, payload)
        map_data = request('GET', f'/gis/developments/{dev_id}/map', token)
        polygon_lots = [lot for lot in map_data['lots'] if lot.get('polygon_wgs84')]
        target = next((lot for lot in polygon_lots if lot['id'] == lot_id), None)
        if not target:
            fail('falha ao importar polígono para lote disponível')
        ok(f'polígono importado para lote disponível {target["lot_number"]}')
    else:
        ok(f'lote alvo {target["lot_number"]} ({target["id"]})')

    clients = request('GET', '/clients?limit=1', token)
    if not clients.get('items'):
        fail('nenhum cliente para reserva')
    client_id = clients['items'][0]['id']

    reservation_id: str | None = None
    if target['status'] == 'available':
        created = request(
            'POST',
            '/reservations',
            token,
            {'client_id': client_id, 'lot_id': target['id']},
        )
        reservation_id = created['id']
        ok(f'reserva criada {reservation_id}')

        map_reserved = request('GET', f'/gis/developments/{dev_id}/map', token)
        reserved_lot = next((lot for lot in map_reserved['lots'] if lot['id'] == target['id']), None)
        if not reserved_lot or reserved_lot['status'] != 'reserved':
            fail(f'status do lote após reserva: {reserved_lot and reserved_lot["status"]}')
        reserved_theme = theme_fill(map_reserved['theme'], 'reserved')
        if reserved_theme != RESERVED_FILL:
            fail(f'cor reservado esperada {RESERVED_FILL}, obtida {reserved_theme}')
        ok('reserva altera status e cor amarela no tema GIS')

        request('POST', f'/reservations/{reservation_id}/cancel', token)
        map_available = request('GET', f'/gis/developments/{dev_id}/map', token)
        restored = next((lot for lot in map_available['lots'] if lot['id'] == target['id']), None)
        if not restored or restored['status'] != 'available':
            fail(f'status após cancelamento: {restored and restored["status"]}')
        ok('cancelamento repõe status disponível')
    else:
        ok('teste de reserva ignorado — lote não disponível')

    dossier = request('GET', f'/gis/lots/{target["id"]}/dossier', token)
    if dossier.get('lot_id') != target['id']:
        fail('dossiê GIS inconsistente')
    ok('dossiê do lote')

    root_env = Path(__file__).resolve().parents[1] / '.env'
    maps_key = os.environ.get('VITE_GOOGLE_MAPS_API_KEY', '').strip()
    if not maps_key and root_env.exists():
        for line in root_env.read_text(encoding='utf-8').splitlines():
            if line.startswith('VITE_GOOGLE_MAPS_API_KEY='):
                maps_key = line.split('=', 1)[1].strip()
    backend_key = theme.get('google_maps_api_key') or ''
    if maps_key or backend_key:
        ok('Google Maps API key configurada')
    else:
        print('[e2e-gis] AVISO — VITE_GOOGLE_MAPS_API_KEY vazia; mapa no browser não renderiza')

    print('[e2e-gis] Concluído com sucesso')


if __name__ == '__main__':
    main()
