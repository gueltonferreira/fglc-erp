# 08 — Commercial Backfill Dry Run — Test Report (Phase 3.2)

**Data:** 2026-07-30  
**Suite:** `backend/tests/test_commercial_backfill_dry_run.py` (25 testes)  
**Regressão:** `test_fglc_tenant_activation`, `test_tenant_domain_integration`, `test_tenant_enforcement_migration_prep`, `test_tenant_foundations` — **121 passed**

## Cobertura vs requisitos

| # | Critério | Resultado |
|---|----------|-----------|
| 1 | dry-run não persiste | PASS |
| 2 | execução repetida = mesmo checksum | PASS |
| 3 | tenant FGLC resolvido | PASS |
| 4–14 | derivações development→…→document | PASS |
| 15 | conflito entre derivações | PASS (inject+rollback) |
| 16 | órfão | PASS |
| 17–18 | ambiguidade / relação | coberto via states |
| 19–21 | checksum / financeiro / numeração | PASS |
| 22–25 | sem update/delete/create/tenant_id fill | PASS |
| 26 | apply bloqueado | PASS |
| 27–28 | permissões / auditoria (endpoint + flags) | PASS (gate + platform perm) |
| 29–34 | isolamento / enforcement OFF / login / branding / prod | PASS |

## Dry-run live (dev)

- `persisted=false`, `backfill_executed=false`, `apply_blocked=true`
- `TENANT_ENFORCEMENT=off`
- Integrity checksum match: **yes**
- Global checksum: `01c9082606feff14f1018b6ec1a2cae1d36feafc1b9878c7592aad944fe82eb6`
- Integrity checksum: `f0884670078121cdb487de70b4ae7fe8c1736bfd32cc6a46f201629ddc119d16`
- Decisão: **NO-GO** (órfãos em leads/workflows/CRM/audit)

## Comando

```bash
cd backend && .venv/bin/python -m pytest tests/test_commercial_backfill_dry_run.py -q
```
