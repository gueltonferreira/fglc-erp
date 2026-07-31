# 08 — Commercial Backfill Dry Run — Implementation (Phase 3.2)

**Estado:** implementada 2026-07-30  
**Commit base:** `0c43a9f` (Fase 3.1)  
**Modo:** `COMMERCIAL_BACKFILL_MODE=dry_run`  
**Apply:** **permanentemente bloqueado** nesta fase

---

## Objectivo

Provar que o backfill comercial FGLC (`tenant_id = a0000000-0000-4000-8000-0000000000f1`) pode ser planeado com segurança — **sem persistir** qualquer alteração.

---

## Módulo

`backend/app/modules/commercial_backfill/`

| Ficheiro | Função |
|----------|--------|
| `catalog.py` | Inventário fechado + classes A–H + ordem futura |
| `analyzers.py` | SELECT-only por tabela (órfãos/conflitos/propostas) |
| `checksums.py` | Integridade financeira / numerações / relações |
| `report_cache.py` | Cache in-process (sem write DB) |
| `services/backfill_service.py` | Engine dry-run / validate / diff |
| `api/router.py` | Endpoints platform |
| `cli.py` | CLI administrativa |
| `constants.py` | Bloqueio de apply |

---

## Flags

| Flag | Default | Notas |
|------|---------|-------|
| `COMMERCIAL_BACKFILL_ENABLED` | `true` fora de prod | Gate APIs |
| `COMMERCIAL_BACKFILL_MODE` | `dry_run` | `apply` não activa apply |
| `COMMERCIAL_BACKFILL_ALLOW_APPLY` | `false` (hard-coded) | Sempre `False` em `tenant_flags` |
| `COMMERCIAL_BACKFILL_STRICT_VALIDATION` | `true` | Órfãos → bloqueio |
| `COMMERCIAL_BACKFILL_BATCH_SIZE` | `500` | Estimativa futura |

---

## API

Prefixo: `/api/v1/platform/migrations/fglc-commercial-backfill`

| Método | Path | Efeito |
|--------|------|--------|
| POST | `/dry-run` | Calcula relatório; `db.rollback()` |
| GET | `/report` | Último relatório do processo |
| GET | `/report/{table}` | Detalhe de tabela |
| POST | `/validate` | Re-executa dry-run resumido |
| GET | `/diff` | Diff entre dois dry-runs |
| POST | `/apply` | **403 sempre** |

Permissão: `PLATFORM_TENANTS_MANAGE`. Header opcional: `X-Correlation-Id`.

CLI:

```bash
cd backend && .venv/bin/python -m app.modules.commercial_backfill.cli dry-run
```

---

## Regras de derivação (resumo)

| Entidade | Regra |
|----------|-------|
| developments / clients / finance_tasks / notifications / obligations / settlements | Coluna `tenant_id` já preenchida (verificar) |
| lots / development_maps | `developments.tenant_id` |
| leads / CRM children | `development` preferido; fallback `client`; conflito se discordarem |
| deals (`workflow_instances`) | `development` → `lot→development` → `client` |
| reservations / contracts | `lot→development`; conflito se `client.tenant_id` diferir |
| payments | `contract→lot→development` |
| receipts / allocations | `payment→…` |
| documents | Owner polimórfico único |
| settlements children | Parent `settlement_obligations.tenant_id` |
| approvals / audit / cash_sessions | Via `users.tenant_id` (REVIEW) |

**Nunca** usar `tenant_id` de payload. Conflitos → `BLOCKED` (sem escolha silenciosa).

---

## Ordem futura de apply (3.3+)

1. developments (verify)  
2. lots / development_maps  
3. clients (verify)  
4. leads  
5. workflow_instances + CRM children  
6. reservations  
7. contracts  
8. payments  
9. receipts  
10. receivables / financial_events / allocations  
11. settlements + payments  
12. obligations children / documents / post-sale / documentation  
13–16. workflow dependents / approvals / audit  

**Pré-requisito de schema (não nesta fase):** migration Alembic a adicionar `tenant_id` nullable nas tabelas classe C.

---

## Garantias desta fase

- Sem `UPDATE`/`INSERT`/`DELETE` comercial  
- Sem preenchimento de `tenant_id`  
- Sem alteração de passwords / users  
- `TENANT_ENFORCEMENT=off`  
- Produção não tocada  
- Apply bloqueado
