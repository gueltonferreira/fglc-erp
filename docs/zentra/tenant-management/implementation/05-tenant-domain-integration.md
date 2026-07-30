# Phase 2.5 — Tenant Domain Integration (sem backfill)

## Objectivo

Preparar a camada de domínio comercial para isolamento por tenant **sem** alterar tabelas operacionais nem migrar dados.

## O que foi implementado

| Camada | Path | Função |
|--------|------|--------|
| Protocols | `platform/domain/protocols.py` | Contratos `DomainRepository`, `TenantScopeStrategy` |
| Registry | `platform/domain/entity_registry.py` | Estratégias direct / join por entidade |
| Query | `platform/domain/query.py` | `TenantAwareQuery` |
| Repository | `platform/domain/repository.py` | `TenantAwareRepository` |
| Guard | `platform/domain/guard.py` | Resolve + assert tenant da entidade |
| RBAC | `platform/domain/rbac.py` | Bridge `data_scope` + membership |
| Domain services | `modules/domain_tenancy/services/domain_services.py` | Serviços preparados (opt-in) |
| API catálogo | `GET /platform/domain-tenancy/catalog` | Metadados das estratégias |

## Estratégias de scoping (sem coluna nova)

| Entidade | Estratégia |
|----------|------------|
| development, client, user, … | `direct` (`tenant_id`) |
| lot | `via_development` |
| reservation, contract | `via_lot_development` |
| payment | `via_contract_lot` |
| receipt | `via_payment_contract` |

## Explicitamente NÃO feito

- Sem Alembic em tabelas comerciais
- Sem backfill de `tenant_id`
- Sem reescrever routers FGLC de vendas/contratos/recibos
- Sem migração de utilizadores / passwords
- Sem activar `TENANT_ENFORCEMENT=hard`

## Compatibilidade FGLC

Serviços legacy (`DevelopmentService`, sales routers, etc.) continuam intactos. Os domain services são **opt-in** para novos caminhos e testes.

## Rollback

Remover módulo `platform/domain` + `modules/domain_tenancy` — zero impacto no ERP actual (não há wiring obrigatório nos routers comerciais).
