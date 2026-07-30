# Phase 2.6 — Commercial Integration Readiness Runbook

## Safe defaults (produção FGLC)

```env
COMMERCIAL_TENANCY_READINESS_ENABLED=false
TENANT_ENFORCEMENT=off
```

A API `/platform/commercial-tenancy/*` responde **404** com a flag off. Os routers comerciais FGLC **não** chamam adapters.

## Staging (observação de catálogo)

```env
TENANT_FOUNDATIONS_ENABLED=true
COMMERCIAL_TENANCY_READINESS_ENABLED=true
TENANT_ENFORCEMENT=off   # manter off
```

Permite consultar o catálogo de readiness. **Não** activa wiring em routers comerciais (`commercial_tenancy_wiring_enabled()` permanece `False` no código da Fase 2.6).

## O que esta flag NÃO faz

- Não faz backfill
- Não migra utilizadores / clientes / contratos / reservas / pagamentos / recibos
- Não altera passwords
- Não altera dados comerciais
- Não activa enforcement hard
- Não liga adapters aos routers de produção

## Rollback

```env
COMMERCIAL_TENANCY_READINESS_ENABLED=false
```

Ou remover o include de `commercial_tenancy_router` em `api/v1/router.py`.

## Próxima etapa

**FASE 2 — CONCLUÍDA** com a selagem da 2.6.

**FASE 3 — FGLC Migration and Activation** (não iniciada): migração controlada de dados e ativação progressiva — fora do âmbito desta fase.
