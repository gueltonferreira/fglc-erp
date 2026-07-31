# 08a — Data Repair Plan (Phase 3.2A)

Nesta base: **0** registos em `DATA_REPAIR_REQUIRED`.

## Política

Reparação só quando a FK parent está **inválida** (dangling) e a regra alternativa não é inequívoca.

## Template (para futuros casos)

| Campo | Valor |
|-------|-------|
| table_name | … |
| record_id | … |
| expected_parent_table | … |
| broken_fk | … |
| proposed_minimal_repair | Restaurar FK parent válida; **não** inventar relações |
| financial_values_change | **false** (obrigatório) |
| numberings_change | **false** (obrigatório) |
| reversible | true preferível |
| requires_business_validation | true |
| status | `documented_not_executed` |

## Situações observadas (não repair)

| Caso | Tratamento |
|------|------------|
| Lead sem development/client | AUTO via owner (não repair) |
| WF sem lead (histórico) | AUTO via owner/starter (não repair) |
| Audit sem user_id | AUTO via entity ou EXCLUDE (não repair) |
| Invariant JSON lot dangling | EXCLUDE (não repair de JSON) |

## Proibição

**Nenhuma reparação executada nesta fase.**
