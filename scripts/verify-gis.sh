#!/usr/bin/env bash
# Verifica o módulo GIS (API + PostgreSQL) sem dados demo.
set -euo pipefail

API="${API_URL:-http://localhost:8000/api/v1}"
EMAIL="${ADMIN_EMAIL:-admin@fglc.com}"
PASSWORD="${ADMIN_PASSWORD:-Admin@123}"

echo "[verify-gis] Login em $API"
TOKEN=$(curl -sf -X POST "$API/auth/login" \
  -H 'Content-Type: application/json' \
  -d "{\"email\":\"$EMAIL\",\"password\":\"$PASSWORD\"}" \
  | python3 -c "import sys,json; print(json.load(sys.stdin)['access_token'])")

DEV=$(curl -sf -H "Authorization: Bearer $TOKEN" "$API/developments?limit=1" \
  | python3 -c "import sys,json; d=json.load(sys.stdin); print(d['items'][0]['id'] if d.get('items') else '')")

if [ -z "$DEV" ]; then
  echo "[verify-gis] ERRO: Nenhum empreendimento encontrado. Cadastre um empreendimento e lotes primeiro."
  exit 1
fi

echo "[verify-gis] Empreendimento: $DEV"

MAP=$(curl -sf -H "Authorization: Bearer $TOKEN" "$API/gis/developments/$DEV/map")
python3 <<PY
import json, os
m = json.loads('''$MAP''')
print('[verify-gis] lots_total:', m.get('lots_total'))
print('[verify-gis] lots_with_geometry:', m.get('lots_with_geometry'))
print('[verify-gis] theme_items:', len(m.get('theme') or []))
assert m.get('lots_total', 0) >= 0
print('[verify-gis] Map API OK')
PY

LOT=$(curl -sf -H "Authorization: Bearer $TOKEN" "$API/lots?development_id=$DEV&limit=1" \
  | python3 -c "import sys,json; print(json.load(sys.stdin)['items'][0]['id'])")

PAYLOAD=$(python3 <<PY
import json
lot_id = "$LOT"
print(json.dumps({
  "feature_collection": {
    "type": "FeatureCollection",
    "features": [{
      "type": "Feature",
      "properties": {"lot_id": lot_id},
      "geometry": {
        "type": "Polygon",
        "coordinates": [[[32.580, -25.970], [32.581, -25.970], [32.581, -25.969], [32.580, -25.969], [32.580, -25.970]]]
      }
    }]
  }
}))
PY
)

echo "[verify-gis] Import GeoJSON de teste para lote $LOT"
IMPORT=$(curl -sf -X POST "$API/gis/developments/$DEV/geometries/geojson" \
  -H "Authorization: Bearer $TOKEN" \
  -H 'Content-Type: application/json' \
  -d "$PAYLOAD")

python3 <<PY
import json
r = json.loads('''$IMPORT''')
assert r.get('updated', 0) >= 1, r
print('[verify-gis] Import OK —', r['updated'], 'lote(s)')
PY

MAP2=$(curl -sf -H "Authorization: Bearer $TOKEN" "$API/gis/developments/$DEV/map")
python3 <<PY
import json
m = json.loads('''$MAP2''')
assert m.get('lots_with_geometry', 0) >= 1
assert m.get('bounds_wgs84') is not None
lots = [l for l in m.get('lots', []) if l.get('polygon_wgs84')]
assert lots, 'polygon_wgs84 em falta'
print('[verify-gis] Polígono WGS84 em PostgreSQL — lote', lots[0].get('lot_number'))
print('[verify-gis] bounds_wgs84', m.get('bounds_wgs84'))
PY

LOT_CHECK=$(curl -sf -H "Authorization: Bearer $TOKEN" "$API/lots/$LOT")
python3 <<PY
import json
l = json.loads('''$LOT_CHECK''')
assert l.get('has_geometry') is True
print('[verify-gis] lots.has_geometry=True no módulo Lotes')
PY

if [ -z "${VITE_GOOGLE_MAPS_API_KEY:-}" ]; then
  if [ -f "$(dirname "$0")/../.env" ]; then
    VITE_GOOGLE_MAPS_API_KEY=$(grep '^VITE_GOOGLE_MAPS_API_KEY=' "$(dirname "$0")/../.env" | cut -d= -f2- || true)
  fi
fi

if [ -n "${VITE_GOOGLE_MAPS_API_KEY:-}" ]; then
  echo "[verify-gis] VITE_GOOGLE_MAPS_API_KEY definida — Google Maps pronto no frontend"
else
  echo "[verify-gis] AVISO: VITE_GOOGLE_MAPS_API_KEY vazia — defina em .env (ver docs/GIS.md)"
fi

echo "[verify-gis] Concluído com sucesso"

echo "[verify-gis] Executando verificação E2E (reserva + cores)…"
"$(dirname "$0")/../backend/.venv/bin/python" "$(dirname "$0")/e2e_gis_verification.py"
