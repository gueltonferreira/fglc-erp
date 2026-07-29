# 01 — Foundations Implementation (Phase 2.1)

> Status: **concluída** · 2026-07-29  
> Escopo: fundações técnicas multitenant reversíveis por feature flags.  
> **Sem** migração de entidades comerciais, **sem** segundo tenant, **sem** alteração de produção.

---

## Objetivo

Introduzir mecanismos de contexto, resolução, anti-spoofing, scoping e observabilidade necessários para evolução multitenant, mantendo compatibilidade total com a FGLC enquanto `TENANT_ENFORCEMENT=false`.

---

## Ficheiros alterados (esta etapa)

### Backend

| Ficheiro | Alteração |
|----------|-----------|
| `backend/app/core/config.py` | 7 feature flags + defaults por ambiente |
| `backend/app/core/tenant_flags.py` | Accessors tipados das flags |
| `backend/app/platform/tenancy/context.py` | `TenantContext` enriquecido (request-scoped via `contextvars`) |
| `backend/app/platform/tenancy/resolver.py` | Resolver foundation com trace e precedência |
| `backend/app/platform/tenancy/middleware.py` | Caminho legacy vs foundations |
| `backend/app/platform/tenancy/spoofing.py` | Detecção de conflitos JWT/header/domain/payload |
| `backend/app/platform/tenancy/scoping.py` | `apply_tenant_scope`, `require_tenant_match`, `reject_payload_tenant_override` |
| `backend/app/platform/tenancy/metrics.py` | Contadores in-process thread-safe |
| `backend/app/platform/tenancy/exceptions.py` | `TenantScopeViolation`, `TenantSpoofingError` |
| `backend/app/platform/tenancy/service.py` | `get_tenant_by_slug_unscoped` para enforcement de status |
| `backend/app/platform/tenancy/__init__.py` | Exports públicos |
| `backend/app/api/deps.py` | Enriquecimento de contexto pós-auth |
| `backend/tests/test_tenant_foundations.py` | 19 testes Phase 2.1 |

### Frontend

| Ficheiro | Alteração |
|----------|-----------|
| `frontend/src/types/tenant.ts` | Tipos de tenant state |
| `frontend/src/services/tenant.ts` | Resolução via platform API |
| `frontend/src/contexts/TenantProvider.tsx` | Provider React |
| `frontend/src/services/api.ts` | Header `X-Tenant-Slug` opcional |
| `frontend/src/App.tsx` | Wrap com `TenantProvider` |
| `frontend/.env.example` | Variáveis `VITE_TENANT_*` documentadas |

---

## Arquitetura

```
Request
  └─ TenantContextMiddleware
       ├─ [foundations OFF] legacy: header/query → fallback FGLC
       └─ [foundations ON]  resolve_tenant_foundation()
            ├─ candidatos: JWT → domain → header → query → platform
            ├─ fallback FGLC (se ALLOW_DEFAULT_TENANT)
            ├─ evaluate_spoofing() → log ou block (flags)
            └─ set_tenant_context() → contextvars
                 └─ finally: clear_tenant_context()
```

### TenantContext (request-scoped)

Campos: `tenant_id`, `slug`, `client_pack`, `tenant_status`, `resolution_source`, `correlation_id`, `is_platform_request`, `authenticated_user_id`, `membership_id`, `is_support_session`, `fallback_used`, `conflict_codes`.

API: `get_current_tenant()`, `require_current_tenant()`, `get_current_tenant_id()`, `is_platform_context()`, `clear_tenant_context()`.

**Nunca** usa variáveis globais mutáveis — apenas `contextvars.ContextVar`.

### Precedência do resolver

1. JWT claim (`tenant_id` / `tenant_slug`)
2. Domínio/subdomínio (`Host`)
3. Header interno (`X-Tenant-Slug`, `X-Tenant-Id`)
4. Query (`tenant=`) — apenas rotas whitelisted
5. Fallback legado FGLC — somente se `ALLOW_DEFAULT_TENANT=true`

---

## Limitações (intencionais nesta fase)

- Tabela `tenant_domains` ainda não existe — mapping hardcoded para `erp.fglc.co.mz`
- Scoping **não** aplicado automaticamente a tabelas comerciais
- Memberships / global identity não implementados
- Header de tenant no frontend desligado por defeito
- Métricas in-process (sem Prometheus/Datadog)

---

## Rollback

1. `TENANT_FOUNDATIONS_ENABLED=false` — middleware volta ao resolver legacy
2. Todas as flags enforcement off
3. Remover `TenantProvider` do frontend (opcional — inofensivo se mantido)
4. Sem migrations — rollback é config-only

---

## Critérios para activar `TENANT_ENFORCEMENT`

Ver `01-feature-flags-runbook.md`. Resumo: isolamento validado em staging, backfill completo, testes E2E verdes, plano de rollback testado, segundo tenant **ainda não** activo.

---

## Próxima etapa recomendada

**Etapa 2 — Database model (platform tables)**: estender `tenants`, membership, subscription, sem alterar dados comerciais.
