#!/usr/bin/env sh
# RC1 Lot Sale release gate — fails unless the API employees hit can complete Lot Sale.
set -e
cd "$(dirname "$0")/.."

BASE="${LOT_SALE_API_BASE:-http://127.0.0.1:8000}"
export LOT_SALE_API_BASE="$BASE"

if [ -x .venv/bin/python ]; then
  PY=.venv/bin/python
elif command -v python3 >/dev/null 2>&1; then
  PY=python3
else
  PY=python
fi

echo "[rc1-lot-sale-gate] API base: $BASE (python=$PY)"
curl -sf "$BASE/health" >/dev/null
curl -sf "$BASE/openapi.json" | "$PY" -c '
import json,sys
paths=json.load(sys.stdin).get("paths") or {}
need=["/api/v1/notifications","/api/v1/workflow/sales/{instance_id}/transition"]
missing=[p for p in need if p not in paths]
if missing:
    raise SystemExit(f"stale API missing routes: {missing}")
print("openapi Lot Sale surface OK")
'

PYTHONPATH=. "$PY" scripts/fglc_lot_sale_e2e.py
echo "[rc1-lot-sale-gate] PASS"
