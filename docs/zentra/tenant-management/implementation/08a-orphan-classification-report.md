# 08a — Orphan Classification Report (Phase 3.2A)

**Total órfãos:** 975 (= Fase 3.2)  
**Sem classificação:** 0  
**Decisão:** GO

## Por tabela

| Tabela | Órfãos | Categorias | Estratégia | Estado |
|--------|--------|------------|------------|--------|
| leads | 16 | I×16 | AUTO | READY |
| workflow_instances | 25 | I×16, C×9 | AUTO | READY |
| commercial_agenda_events | 10 | I×10 | AUTO | READY |
| commercial_reminders | 10 | I×10 | AUTO | READY |
| audit_logs | 914 | I×858, D×56 | AUTO + EXCLUDE | READY (+ exclusões) |

## Categorias usadas

| Cat | Label | N | Notas |
|-----|-------|---|-------|
| C | Histórico sem parent actual | 9 | WF-NOTIF cancelled; subject lead apagado; owner/starter FGLC |
| D | Técnico/sistema | 56 | `business_invariant` sem entity_id |
| I | Derivação alternativa segura | 910 | owner / assignee / entity polimórfica |

Categorias A/B/E/F/G/H/J/K/L: **0** nesta base.

## Causas técnicas

### leads (16)
- `development_id` e `client_id` ambos NULL
- Owner FGLC inequívoco → AUTO via `owner_id`

### workflow_instances (25)
- Sem development/lot/client
- 16 ligados a leads órfãos; 9 históricos cancelados sem lead
- `owner_id.tenant_id == started_by_id.tenant_id == FGLC` → AUTO

### agenda / reminders (20)
- Lead sem path commercial; assignee/user FGLC e alinhado → AUTO

### audit_logs (914)
- `user_id` NULL (sistema/async)
- 858 resolvíveis por `entity_name+entity_id` → AUTO
- 56 `business_invariant` → SAFE_EXCLUSION (JSON lot_id incompleto: 28/56 FGLC, 8 dangling — **não** usado)

## Checksums

| Nome | Valor |
|------|-------|
| orphan_set | `651e05ae569934bf2a0490e32c081a0be1dabd7893658108dce260e51ce875a4` |
| categories | `24b735038aba2db9722a71c31fd0a76a150d7ef927219afa0ccfac0cb4710087` |
| decisions | `db46a4d5ffdb7b143b43c1f95b9d8f6a78dc6f82678f7c6b1d1dcadaeda74a5f` |
| phase32_global | `01c9082606feff14f1018b6ec1a2cae1d36feafc1b9878c7592aad944fe82eb6` (inalterado) |
| integrity | `f0884670078121cdb487de70b4ae7fe8c1736bfd32cc6a46f201629ddc119d16` (inalterado) |
