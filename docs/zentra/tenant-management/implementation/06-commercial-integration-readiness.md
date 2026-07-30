# Phase 2.6 — Commercial Integration Readiness (sem backfill)

> **Selada** · encerra oficialmente a **FASE 2** (ver `PHASE-2-CLOSURE.md`).

## Objectivo

Preparar o código comercial existente para consumir a infraestrutura multi-tenant das fases 2.3–2.5 **sem** alterar comportamento em produção e **sem** migrar dados.

## O que foi implementado

| Camada | Path | Função |
|--------|------|--------|
| Flag | `COMMERCIAL_TENANCY_READINESS_ENABLED` | Default **false**; gate da API de status |
| Wiring lock | `commercial_tenancy_wiring_enabled()` | Sempre **False** nesta fase |
| Protocols | `modules/commercial_tenancy/protocols.py` | Contratos guard / list |
| Adapters | `modules/commercial_tenancy/adapters/*` | Wrappers opt-in por módulo comercial |
| Readiness | `CommercialReadinessService` | Catálogo de cobertura |
| API | `GET /platform/commercial-tenancy/status` | 404 se flag off |

## Módulos cobertos por adapters

sales · reservations · receipts · finance · documentation · contracts · clients · lots · developments

Cada adapter consome apenas APIs seladas (`DomainTenantGuard`, `*DomainService`, registry).

## Explicitamente NÃO feito

- Sem wiring nos routers comerciais FGLC
- Sem Alembic / alteração de tabelas comerciais
- Sem backfill de `tenant_id`
- Sem migração de utilizadores, clientes, contratos, reservas, pagamentos, recibos
- Sem alteração de passwords
- Sem activar `TENANT_ENFORCEMENT` (permanece **off**)
- Sem push / deploy
- Sem iniciar Fase 3

## Compatibilidade FGLC

Routers e serviços legacy continuam intactos. Adapters são **opt-in** para testes e preparação da Fase 3. `commercial_tenancy_wiring_enabled()` permanece `False`.

## Encerramento Fase 2

Com a selagem desta etapa (2.6), a **FASE 2 está CONCLUÍDA**.  
Próxima fase (não iniciada): **FASE 3 — FGLC Migration and Activation**.

## Rollback

1. Manter `COMMERCIAL_TENANCY_READINESS_ENABLED=false` (default)
2. Remover módulo `modules/commercial_tenancy` + include no router — zero impacto ERP
