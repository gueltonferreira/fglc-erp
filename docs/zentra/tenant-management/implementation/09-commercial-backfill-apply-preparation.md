# 09 — Commercial Backfill Apply Preparation (Phase 3.3)

**Estado:** implementada 2026-07-31  
**Modo:** **READINESS ONLY**  
**Apply real:** bloqueado até Fase 3.5 (fluxo de controlo em 3.4)

---

## Objectivo

Preparar a infraestrutura completa para um apply futuro **sem escrever** `tenant_id` nem alterar dados comerciais.

## Componentes (todos READY)

| Componente | Função | Escreve DB? |
|------------|--------|-------------|
| BackfillApplyEngine | Orquestração prepare/validate/simulate | Não |
| TransactionManager | Plano de savepoints / isolation | Não |
| BatchExecutor | Planos SQL por batch | Não |
| CheckpointManager | Checkpoints ordenados in-memory | Não |
| RollbackManager | Journal de reversão | Não |
| ProgressTracker | Métricas de simulação | Não |
| ApplyValidator | Gates pré-apply | Não |
| AuditLogger | Eventos in-process | Não |
| DryRunComparator | Diff de dois dry-runs | Não |
| ResumeEngine | Cursor de resume | Não |

## CLI

```bash
python -m app.modules.commercial_backfill.cli prepare-apply
python -m app.modules.commercial_backfill.cli validate-apply
python -m app.modules.commercial_backfill.cli simulate-apply
python -m app.modules.commercial_backfill.cli estimate-runtime
python -m app.modules.commercial_backfill.cli estimate-batches
python -m app.modules.commercial_backfill.cli show-checkpoints
python -m app.modules.commercial_backfill.cli resume-status
python -m app.modules.commercial_backfill.cli rollback-status
```

## API

Prefixo: `/api/v1/platform/migrations/fglc-commercial-backfill`

| Método | Path |
|--------|------|
| POST | `/prepare-apply` |
| POST | `/validate-apply` |
| POST | `/simulate-apply` |
| GET | `/estimate-runtime` |
| GET | `/estimate-batches` |
| GET | `/checkpoints` |
| GET | `/resume-status` |
| GET | `/rollback-status` |
| GET | `/components` |
| POST | `/execute-apply` → **403** |

## Confirmação dupla (3.4)

Frases reservadas (não desbloqueiam 3.3):

- `APPLY-FGLC-COMMERCIAL-BACKFILL`
- `I-UNDERSTAND-THIS-WRITES-TENANT-ID`

## Garantias 3.3

- Sem UPDATE / INSERT / DELETE comercial  
- Sem preenchimento de `tenant_id`  
- Sem migrations / deploy / push  
- `TENANT_ENFORCEMENT=off`  
- Produção inalterada
