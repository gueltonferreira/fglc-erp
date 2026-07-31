# 08a — Orphan Resolution Implementation (Phase 3.2A)

**Estado:** implementada 2026-07-31  
**Base:** Fase 3.2 dry-run (975 órfãos)  
**Modo:** classificação + planeamento **apenas**  
**Proibido:** apply, backfill, writes de `tenant_id`, delete, relações artificiais

---

## Objectivo

Classificar os **975** órfãos do dry-run 3.2, definir estratégias seguras e preparar mapping/repair **sem executar**.

## Módulo

| Ficheiro | Função |
|----------|--------|
| `orphan_taxonomy.py` | Categorias A–L + estratégias |
| `services/orphan_service.py` | Classificador read-only + export + checksums |
| `api/router.py` | Endpoints `/orphans*` |
| `cli.py` | `orphans` / `orphans-validate` / `orphans-export` / `orphans-diff` |

## API

| Método | Path | Efeito |
|--------|------|--------|
| GET | `/orphans` | Lista (filtros table/category/state) |
| GET | `/orphans/{table}/{id}` | Detalhe sanitizado |
| GET | `/orphans/export` | Manual mapping JSON/CSV |
| POST | `/orphans/validate` | Reclassifica + valida cobertura |
| GET | `/orphans/diff` | Diff entre duas classificações |
| POST | `/orphans/resolve` | **403 sempre** |

## Resultado (dev DB)

| Estratégia | N |
|------------|---|
| AUTO_RESOLVABLE | 919 |
| SAFE_EXCLUSION | 56 |
| MANUAL_MAPPING | 0 |
| DATA_REPAIR | 0 |
| BLOCKER | 0 |
| Sem classificação | 0 |

**Decisão:** GO (classificação completa; apply continua bloqueado)

## Regras alternativas (documentadas, não aplicadas)

1. `leads` → `owner_id → users.tenant_id`
2. `workflow_instances` → `owner_id` (= `started_by_id`)
3. `commercial_agenda_events` → `assigned_to` == `lead.owner`
4. `commercial_reminders` → `user_id → users.tenant_id`
5. `audit_logs` → `entity_name + entity_id` (matriz comercial)
6. `audit_logs` `business_invariant` → **SAFE_EXCLUSION**
