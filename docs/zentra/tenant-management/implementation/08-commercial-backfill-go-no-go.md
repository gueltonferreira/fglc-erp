# 08 — Commercial Backfill GO / NO-GO (Phase 3.2)

**Data:** 2026-07-30  
**Ambiente analisado:** desenvolvimento local (não produção)

## Decisão: NO-GO para apply futuro imediato

O dry-run **cumpriu** o objectivo da Fase 3.2 (inventário + projecção + integridade sem persistência).  
**Não** autoriza apply (Fase 3.3) enquanto existirem bloqueios abaixo.

## Critérios de aceitação 3.2

| Critério | Estado |
|----------|--------|
| Dry-run sem persistência | ✅ |
| Tabelas classificadas | ✅ (54) |
| Regras documentadas | ✅ |
| Conflitos/órfãos identificados | ✅ |
| Checksums disponíveis | ✅ |
| Financeiro intacto | ✅ PRESERVADA |
| Numerações intactas | ✅ PRESERVADAS |
| Ordem futura validada | ✅ |
| Apply bloqueado | ✅ |
| Testes passam | ✅ |
| `tenant_id` comercial não preenchido | ✅ |
| `TENANT_ENFORCEMENT=off` | ✅ |
| Produção não alterada | ✅ |
| Relatório GO/NO-GO | ✅ |

## Métricas

| Métrica | Valor |
|---------|-------|
| Tabelas inventariadas | 54 |
| In-scope | 42 |
| Registos analisados | 24 374 |
| Projectados a preencher (futuro) | 20 263 |
| Conflitos | 0 |
| Órfãos | 975 |
| Ambiguidades | 0 |
| Checksum global | `01c90826…fe82eb6` |
| Checksum integridade | `f0884670…c119d16` (before=projected) |

## Bloqueios críticos (impedem GO de apply)

1. **leads** — 16 órfãos sem `development_id` nem `client_id`
2. **workflow_instances** — 25 órfãos sem development/lot/client
3. **commercial_agenda_events** — 10 órfãos (leads sem tenant path)
4. **commercial_reminders** — 10 órfãos (idem)
5. **audit_logs** — 914 sem `user_id` (strict validation)

## Review required (não bloqueiam sozinhos após limpeza de órfãos)

- cash_sessions, workflow_event_log, approval_* (derivação via user)

## Pré-requisitos para GO em Fase 3.3

1. ~~Remediação ou classificação explícita dos órfãos~~ → **concluída em 3.2A** (`08a-orphan-go-no-go.md`): 919 AUTO + 56 EXCLUDE; 0 blockers
2. Incorporar regras alternativas I no motor de dry-run futuro
3. Migration schema: `tenant_id` nullable nas tabelas C (staging only primeiro)
4. Dry-run limpo pós-regras em staging
5. Plano de batches + janela de manutenção
6. Backup certificado

## Actualização 3.2A (2026-07-31)

Classificação completa dos 975 órfãos: **GO** para preparação de apply.  
Dry-run 3.2 permanece NO-GO até o motor adoptar regras alternativas.  
**Não** executar apply nesta fase. Endpoint `/apply` e `/orphans/resolve` devolvem 403.
