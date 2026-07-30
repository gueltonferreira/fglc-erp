# Phase 2.6 — Commercial Integration Readiness · Test Report

Data: 2026-07-30

## Suite

`backend/tests/test_commercial_tenancy_readiness.py` — **33 passed** (incl. parametrize legacy imports)

| # | Caso | Resultado |
|---|------|-----------|
| 01 | Flag readiness default off | PASS |
| 02 | Wiring permanently off | PASS |
| 03 | Readiness requer foundations | PASS |
| 04 | Readiness on com foundations+flag | PASS |
| 05 | 9 módulos comerciais com adapter | PASS |
| 06 | Status sem mutation/wiring | PASS |
| 07 | Helpers module_ready | PASS |
| 08–12 | Adapters domain + assert | PASS |
| 13 | Imports legacy comerciais (14 cases) | PASS |
| 14 | Routers sem referência a adapters | PASS |
| 15 | Router platform registado | PASS |
| 16–17 | Gate API 404/allow | PASS |
| 18 | Sem migration comercial | PASS |
| 19 | List lots read-only | PASS |
| 20 | Auth FGLC importável | PASS |

## Regressão obrigatória

- Domain · Enforcement · Global Identity · Foundations · Database Model → **155 passed** (conjunto)
- Frontend typecheck → OK
- Compatibilidade FGLC (login/path untouched; commercial routers unwired) → OK

## Non-goals verificados

- `backfill_executed=false`
- `wiring_enabled=false`
- `production_paths_changed=false`
