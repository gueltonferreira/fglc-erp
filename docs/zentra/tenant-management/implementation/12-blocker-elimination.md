# 12 — Eliminação dos bloqueadores GO/NO-GO (Phase 3.6)

**Estado:** implementada 2026-07-31  
**Modo:** schema prep + gates operacionais — **ZERO FILLS**  
**Apply real:** ainda bloqueado

---

## Os 3 bloqueadores da Fase 3.5

### 1. `schema_tenant_id_present`

| Campo | Detalhe |
|-------|---------|
| **Origem** | Tabelas comerciais classe C sem coluna `tenant_id` (36 tabelas; ~20 263 rows) |
| **Impacto** | Apply impossível — não existe coluna para UPDATE |
| **Condição** | `information_schema` sem `tenant_id` em tabelas com `to_fill > 0` |
| **Probabilidade** | Certa até migration |
| **Mitigação** | Alembic **043** — adiciona `tenant_id UUID NULL` + índice; **sem** backfill |

### 2. `backup_certified`

| Campo | Detalhe |
|-------|---------|
| **Origem** | Decisão operacional; flag `COMMERCIAL_BACKFILL_BACKUP_CERTIFIED` default false |
| **Impacto** | Risco de perda irreversível se Apply falhar sem backup |
| **Condição** | Flag false no ambiente |
| **Probabilidade** | Certa até certificação humana |
| **Mitigação** | **Não** auto-certificar. Movido para `OperationalExecutionGate` — bloqueia execução enquanto false |

### 3. `staging_window_approved`

| Campo | Detalhe |
|-------|---------|
| **Origem** | Decisão operacional; flag `COMMERCIAL_BACKFILL_STAGING_WINDOW_APPROVED` default false |
| **Impacto** | Apply fora de janela pode afectar utilizadores |
| **Condição** | Flag false |
| **Probabilidade** | Certa até aprovação |
| **Mitigação** | Gate de execução automático; GO técnico pode passar, live Apply continua proibido |

---

## Correcções de código

1. Migration `043_commercial_tenant_id_nullable.py` aplicada (dev) — colunas nullable, valores NULL  
2. Catálogo actualizado (`has_tenant_id_column=True`, classe C→B)  
3. `_summarize.total_to_fill` conta fills mesmo com coluna presente  
4. GO/NO-GO: backup/staging = `severity=operational` (não blockers técnicos)  
5. `OperationalExecutionGate` wired em `execute_apply` / `execute_live` / `force_live`

## Riscos residuais (mínimos)

1. `alt_derivation_wiring` — regras 3.2A no executor live  
2. `safe_exclusions_remain_null` — 56 audit invariants de propósito  
3. `estimate_model_only` — tempos modelo  
4. `operational_certs_pending` — backup/janela ainda por certificar (gate de execução)

## Garantias

- Apply **não** executado  
- `tenant_id` **não** preenchido (coluna existe, valores NULL)  
- Produção remota **não** alterada (schema só no ambiente local/dev desta sessão)  
- `TENANT_ENFORCEMENT=off`  
- Live flags hard-false  

## Decisão pós-3.6

**GO** (0 bloqueadores técnicos)  
Execução real continua bloqueada pelos gates operacionais + flags live.
