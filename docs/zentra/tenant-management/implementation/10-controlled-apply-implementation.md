# 10 — Controlled Apply Implementation (Phase 3.4)

**Estado:** implementada 2026-07-31  
**Modo:** **CONTROL FLOW READY — LIVE WRITES BLOCKED**  
**Apply real:** bloqueado até Fase 3.5

---

## Objectivo

Implementar o fluxo completo de execução controlada do Apply (prepare → confirm → start → pause → resume → rollback → verify) **sem escrever** `tenant_id` e **sem** iniciar o Apply live.

## Componentes

| Componente | Estado | Escreve DB? |
|------------|--------|-------------|
| Apply Engine (3.3) | READY | Não |
| ControlledApplyController | READY | Não (rehearsal) |
| Execution Flow | READY | Não |
| Batch Processing | READY | Não (plan only) |
| Checkpoints | READY | Não (simulado) |
| Rollback | READY | Não (no-op data) |
| Resume | READY | Não (rehearsal) |
| Audit / Metrics | READY | In-process only |
| Pre/post batch compare | READY | SELECT only |

## Fluxo

1. **prepare** — plano de batches/checkpoints + integrity baseline  
2. **confirm** — frases dual obrigatórias (não activa live)  
3. **start** — ensaio do fluxo (validate → batch plan → checkpoint → compare); **zero UPDATE**  
4. **pause / resume** — interrompe e retoma o ensaio  
5. **rollback** — valida journal; no-op contra dados (nada escrito)  
6. **status / verify** — estado + gates (apply não executado, enforcement OFF)

## Gates hard-coded

- `commercial_backfill_allow_apply()` → `False`
- `controlled_apply_live_enabled()` → `False`
- `force_live=True` → `ApplyNotAllowedError`
- `POST /execute-apply` → **403**
- `TENANT_ENFORCEMENT` permanece **off**

## Frases de confirmação

- `APPLY-FGLC-COMMERCIAL-BACKFILL`
- `I-UNDERSTAND-THIS-WRITES-TENANT-ID`

Confirmar **não** desbloqueia escrita em 3.4.

## Garantias 3.4

- Apply **não** iniciado (live)  
- `tenant_id` **não** preenchido  
- Produção **não** alterada  
- `TENANT_ENFORCEMENT=off`  
- Rollback / resume / batches validados em rehearsal  
- Sem migrations / deploy / push

## Próxima etapa

**FASE 3.5 — EXECUÇÃO CONTROLADA DO APPLY** (live writes, sob confirmação e staging window).
