# 08 — Commercial Backfill Inventory (Phase 3.2)

Inventário fechado: **54** entradas catalogadas (42 in-scope + 12 out-of-scope/virtual).

## Classes

| Código | Significado |
|--------|-------------|
| A | `tenant_id` existe e preenchido |
| B | `tenant_id` existe e null |
| C | coluna `tenant_id` ainda não existe |
| D | derivação directa |
| E | derivação por join |
| F | ambíguo / multi-path |
| G | risco de órfãos |
| H | fora de escopo |

## Tabelas in-scope (42)

| Tabela | Classes | Derivação | Coluna tid? |
|--------|---------|-----------|-------------|
| developments | A,D | direct | sim |
| clients | A,D | direct | sim |
| finance_tasks | A,D | direct | sim |
| notifications | A,D | direct | sim |
| development_financial_obligations | A,D | direct | sim |
| settlement_obligations | A,D,F | direct+check | sim |
| lots | C,E,G | via_development | não |
| leads | C,E,F,G | multi | não |
| workflow_instances (deals) | C,E,F,G | multi | não |
| reservations | C,E,F,G | lot+client | não |
| contracts | C,E,F,G | lot+client | não |
| payments | C,E,G | contract→… | não |
| receipts | C,E,G | payment→… | não |
| documents | C,E,F,G | owner | não |
| commercial_* (4) | C,E,G | via_lead | não |
| development_maps | C,E,G | via_development | não |
| receivables / financial_events / payment_allocations | C,E,(F),G | joins | não |
| cash_sessions | C,E,G | via_user | não |
| settlement_payments (+ attachments) | C,E,G | via_settlement | não |
| development_obligation_* children | C,E,G | via_obligation | não |
| post_sale_* | C,E,(F),G | client/lot | não |
| sale_documentation_* | C,E,G | workflow/contract | não |
| workflow_transitions (+ docs, event_log) | C,E,G | via_workflow | não |
| approval_requests (+ steps/decisions/executions) | C,E,F,G | via_user | não |
| audit_logs | C,E,G | via_user | não |

## Out of scope / virtual (12)

- `installments` — não existe; schedule em `payments.installment_number`
- `deals` — alias de `workflow_instances`
- `attachments` — coberto por tabelas `*_attachments`
- `users`, `company_settings` — identidade/branding (Fase 3.1)
- `approval_policies` / operations / escalation* / policy_steps / delegations — catálogo global
- `payment_plan_templates` — templates globais

## Snapshot dry-run (dev DB 2026-07-30)

| Métrica | Valor |
|---------|-------|
| Registos analisados (in-scope) | 24 374 |
| Projectados para backfill futuro | 20 263 |
| Conflitos | 0 |
| Órfãos | 975 |
| Ambiguidades | 0 |
| Decisão dry-run 3.2 | **NO-GO** (órfãos) |

## Fase 3.2A — classificação de órfãos (2026-07-31)

Ver `08a-orphan-classification-report.md`.

| Estratégia | N |
|------------|---|
| AUTO_RESOLVABLE | 919 |
| SAFE_EXCLUSION | 56 |
| MANUAL / REPAIR / BLOCKER | 0 |
| Sem classificação | 0 |
| Decisão 3.2A | **GO** (classificação; apply ainda bloqueado) |
