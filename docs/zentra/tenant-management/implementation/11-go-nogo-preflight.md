# 11 — GO/NO-GO para execução do backfill (Phase 3.5)

**Estado:** implementada 2026-07-31  
**Modo:** **PREFLIGHT ONLY — ZERO WRITES**  
**Apply real:** ainda **não** autorizado nesta fase (mesmo com GO futuro)

---

## Objectivo

Validação final antes do primeiro Apply real: pré-requisitos, integridade, checkpoints, rollback, resume, batches, performance/tempo, impacto e possibilidade de rollback completo.

## Decisão (ambiente local avaliado)

**NO-GO**

Bloqueadores activos (mínimo esperado neste ambiente):

1. **schema_tenant_id_present** — colunas `tenant_id` ausentes nas tabelas comerciais com `to_fill` (ex.: `lots`)
2. **backup_certified** — `COMMERCIAL_BACKFILL_BACKUP_CERTIFIED=false`
3. **staging_window_approved** — `COMMERCIAL_BACKFILL_STAGING_WINDOW_APPROVED=false`

Engines (Apply / Rollback / Resume / Batches / Checkpoints): **READY**  
`tenant_id` comercial: **não preenchido**  
`TENANT_ENFORCEMENT`: **OFF**  
Produção: **não alterada**

## Métricas (baseline)

| Métrica | Valor |
|---------|-------|
| Registos in-scope | 24 374 |
| A preencher | 20 263 |
| Batches (~500) | ~41 |
| Checkpoints | ~64 |
| Tempo estimado | ~103 s (modelo) |
| Órfãos classificados | 975 (0 blockers) |

## Estratégias (no relatório)

- **Rollback:** halt → abort txn → reverse batches newest→oldest → re-check integrity → enforcement OFF  
- **Recuperação:** resume a partir do último checkpoint válido; integrity drift → rollback  
- **Monitorização:** batches/rows/checkpoint/checksum/elapsed + alertas de falha

## CLI / API

```bash
python -m app.modules.commercial_backfill.cli go-nogo
python -m app.modules.commercial_backfill.cli go-nogo-report
```

| Método | Path |
|--------|------|
| POST | `/go-nogo` |
| GET | `/go-nogo` |
| GET | `/go-nogo/allow-apply` → sempre `allowed=false` em 3.5 |

## Critérios para GO futuro

1. Migration Alembic: `tenant_id` nullable nas tabelas classe C (staging → prod)  
2. Backup certificado (`COMMERCIAL_BACKFILL_BACKUP_CERTIFIED=true`)  
3. Janela staging/manutenção aprovada  
4. Revalidar `go-nogo` com `blocker_count=0`  
5. Só então iniciar execução controlada do backfill

## Garantias 3.5

- Sem UPDATE/INSERT/DELETE comercial  
- Sem preenchimento de `tenant_id`  
- Sem activar `TENANT_ENFORCEMENT`  
- Sem desbloquear live Apply (`allow_apply` / `controlled_apply_live` hard-false)  
- Sem push/deploy
