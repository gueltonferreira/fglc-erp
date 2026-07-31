# 08 — Commercial Backfill Dry Run — Runbook (Phase 3.2)

## Pré-condições

- HEAD ≥ `0c43a9f` (Fase 3.1)
- Tenant FGLC presente (`slug=fglc`, UUID canónico)
- `TENANT_ENFORCEMENT=off`
- **Não** correr em produção com intent de apply

## Flags recomendadas (dev/staging)

```env
TENANT_FOUNDATIONS_ENABLED=true
COMMERCIAL_BACKFILL_ENABLED=true
COMMERCIAL_BACKFILL_MODE=dry_run
COMMERCIAL_BACKFILL_ALLOW_APPLY=false
COMMERCIAL_BACKFILL_STRICT_VALIDATION=true
COMMERCIAL_BACKFILL_BATCH_SIZE=500
TENANT_ENFORCEMENT=off
```

## Executar dry-run

```bash
cd backend
.venv/bin/python -m app.modules.commercial_backfill.cli dry-run
.venv/bin/python -m app.modules.commercial_backfill.cli validate
```

HTTP (com token platform):

```http
POST /api/v1/platform/migrations/fglc-commercial-backfill/dry-run
X-Correlation-Id: <uuid>
```

## Consultar

```http
GET /api/v1/platform/migrations/fglc-commercial-backfill/report
GET /api/v1/platform/migrations/fglc-commercial-backfill/report/lots
GET /api/v1/platform/migrations/fglc-commercial-backfill/diff
POST /api/v1/platform/migrations/fglc-commercial-backfill/validate
```

## Apply

```http
POST /api/v1/platform/migrations/fglc-commercial-backfill/apply
→ 403 Forbidden (Phase 3.2)
```

## Interpretação

| Estado tabela | Acção |
|---------------|-------|
| READY | OK para futuro apply após schema |
| REVIEW_REQUIRED | Aprovar regra (approvals/audit/cash/event_log) |
| BLOCKED | Corrigir órfãos/conflitos **antes** de 3.3 apply |
| OUT_OF_SCOPE | Ignorar |

## Batch size futuro

`500` — equilíbrio lock vs round-trips em joins profundos (payments/receipts/documents). Ajustar só com medição de lock time.

## Proibições

- Não apply  
- Não migration de colunas em produção nesta fase  
- Não activar enforcement  
- Não iniciar Fase 3.3 automaticamente
