# 08a — Orphan Resolution Test Report (Phase 3.2A)

**Suite:** `tests/test_commercial_backfill_orphans.py` (20)  
**Regressão 3.2:** `tests/test_commercial_backfill_dry_run.py` — **45 passed** conjunto

| # | Critério | Resultado |
|---|----------|-----------|
| 1 | Todos classificados | PASS |
| 2 | Sem categoria genérica | PASS |
| 3 | Auto determinística | PASS |
| 4 | Safe exclusion fora do backfill | PASS |
| 5 | Manual mapping não aplicado | PASS |
| 6 | Data repair não executado | PASS |
| 7 | Blocker impede GO | PASS |
| 8–14 | Parent/histórico/técnico/polimórfico/divergência | PASS |
| 15–16 | Export sanitizado + checksum | PASS |
| 17–21 | Sem writes / financeiro / numeração / enforcement / apply | PASS |
| 22–26 | Users/login/branding/prod | PASS (users/hashes intactos; apply 403) |

```bash
cd backend && .venv/bin/python -m pytest \
  tests/test_commercial_backfill_orphans.py \
  tests/test_commercial_backfill_dry_run.py -q
```
