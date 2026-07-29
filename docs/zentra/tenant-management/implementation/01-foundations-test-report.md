# 01 — Foundations Test Report (Phase 2.1)

> Data: 2026-07-29  
> Ambiente: local (PostgreSQL + venv backend)

---

## Suites executadas

```bash
cd backend && ./venv/bin/python -m pytest tests/test_tenant_foundations.py tests/test_zentra_tenancy.py -q
```

**Resultado: 27 passed, 0 failed**

| Suite | Testes | Resultado |
|-------|--------|-----------|
| `test_tenant_foundations.py` | 19 | PASS |
| `test_zentra_tenancy.py` | 8 | PASS |

---

## Casos obrigatórios (Phase 2.1)

| # | Caso | Teste | Resultado |
|---|------|-------|-----------|
| 1 | Resolução por domínio | `test_domain_resolution` | PASS |
| 2 | Resolução por JWT | `test_jwt_resolution` | PASS |
| 3 | Fallback FGLC com flag | `test_fglc_fallback_when_allowed` | PASS |
| 4 | Fallback bloqueado (enforcement) | `test_fallback_blocked_without_allow_default` | PASS |
| 5 | Conflito domínio vs JWT (log) | `test_domain_jwt_conflict_logged_not_blocked` | PASS |
| 6 | Conflito header vs JWT (strict) | `test_header_jwt_conflict_blocked_in_strict_mode` | PASS |
| 7 | Tenant inexistente | `test_nonexistent_tenant_rejected_with_enforcement` | PASS |
| 8 | Tenant suspenso | `test_suspended_tenant_blocked` | PASS |
| 9 | Rota platform | `test_platform_route_context` | PASS |
| 10 | Limpeza de contexto | `test_context_cleared_after_request` | PASS |
| 11 | Isolamento concorrente | `test_concurrent_context_isolation` | PASS |
| 12 | Logging com tenant_id | `test_structured_logging_includes_tenant_id` | PASS |
| 13 | Payload tenant_id não prevalece | `test_payload_tenant_id_rejected` | PASS |
| 14 | Login FGLC | `test_fglc_login_compatible` | PASS |
| 15 | FGLC com enforcement off | `test_fglc_health_with_enforcement_off` | PASS |

---

## Regressões

- `test_zentra_tenancy.py` — **sem regressões**
- Login FGLC — **funcional**
- Platform endpoints (`/platform/info`, `/platform/branding`, `/health`) — **funcionais**

---

## Riscos pendentes

1. Mapping de domínio hardcoded — substituir por `tenant_domains` na etapa 3
2. Métricas in-process não exportadas para APM
3. Frontend tenant header desligado por defeito — activar apenas em staging quando necessário
4. `get_tenant_by_slug_unscoped` expõe tenants suspensos ao resolver — comportamento intencional para enforcement

---

## Produção

**NÃO ALTERADA** — defaults de produção mantêm `TENANT_FOUNDATIONS_ENABLED=false` automático.
