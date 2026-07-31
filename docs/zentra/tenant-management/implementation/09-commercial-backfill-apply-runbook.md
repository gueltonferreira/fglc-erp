# 09 — Commercial Backfill Apply Runbook (Phase 3.3)

## Pré-condições

- Fases 3.1 / 3.2 / 3.2A concluídas
- `COMMERCIAL_BACKFILL_ENABLED=true` (dev/staging)
- `TENANT_ENFORCEMENT=off`
- `COMMERCIAL_BACKFILL_ALLOW_APPLY` permanece **ineficaz** (hard-blocked)

## Sequência de preparação

```bash
cd backend
.venv/bin/python -m app.modules.commercial_backfill.cli prepare-apply
.venv/bin/python -m app.modules.commercial_backfill.cli validate-apply
.venv/bin/python -m app.modules.commercial_backfill.cli simulate-apply
.venv/bin/python -m app.modules.commercial_backfill.cli show-checkpoints
.venv/bin/python -m app.modules.commercial_backfill.cli resume-status
.venv/bin/python -m app.modules.commercial_backfill.cli rollback-status
.venv/bin/python -m app.modules.commercial_backfill.cli estimate-runtime
```

## Interpretação

| Comando | Esperado |
|---------|----------|
| prepare-apply | `components.*.READY`, `tenant_id_written=false` |
| validate-apply | `ok=true`, `apply_allowed=false` |
| simulate-apply | `rows_updated=0` |
| execute-apply / apply | **403 / blocked** |

## Batch size

Default `COMMERCIAL_BACKFILL_BATCH_SIZE=500` (1–5000).  
Estimativa agregada ≈ 41 batches para 20 263 rows; checkpoints por tabela podem totalizar mais slots.

## Proibições

- Não correr apply real  
- Não ativar enforcement  
- Não migrar schema em produção nesta fase
