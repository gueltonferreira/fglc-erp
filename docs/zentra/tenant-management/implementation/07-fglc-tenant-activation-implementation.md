# Phase 3.1 — FGLC Tenant Activation (controlled, no commercial backfill)

## Objectivo

Tornar a FGLC o primeiro tenant oficial da Zentra, criando apenas registos de **plataforma**:
tenant, domínio, branding, settings, plano/subscription, roles, GlobalUsers, LegacyIdentityLinks, Memberships.

## O que esta fase cria

| Artefacto | Notas |
|-----------|--------|
| Tenant FGLC | Reutiliza UUID/slug canónicos; reconcilia MZ / Africa/Maputo / pt-MZ / MZN |
| Domínios | `erp.fglc.co.mz` (primary) + `fglc.local` / `fglc.zentra.local` |
| Branding FGLC | Preserva identidade FGLC (não Zentra) |
| TenantSettings | Numerações preservadas (CT/RC/…); sem reset de sequências |
| Plano `fglc_legacy_enterprise` | Sem cobrança; limites não bloqueiam |
| Roles tenant | owner, administrator, manager, commercial, cashier, auditor |
| GlobalUsers + links + memberships | Inventário operacional explícito; hash copiado sem rehash |

## O que NÃO cria / NÃO faz

- Sem backfill comercial (`lots`, `clients`, `contracts`, …)
- Sem preenchimento de `tenant_id` comercial join-scoped
- Sem alteração de passwords
- Sem segundo tenant
- Sem activar `TENANT_ENFORCEMENT` soft/hard
- Sem `GLOBAL_IDENTITY_LOGIN_ENABLED` / `REQUIRE_ACTIVE_MEMBERSHIP` / `ALLOW_TENANT_SWITCHING`
- Sem push / deploy / produção apply

## Modos

| Flag | Default |
|------|---------|
| `FGLC_TENANT_ACTIVATION_ENABLED` | true fora de produção |
| `FGLC_TENANT_ACTIVATION_MODE` | `dry_run` |
| `FGLC_IDENTITY_LINKING_ENABLED` | false |
| `FGLC_MEMBERSHIP_BOOTSTRAP_ENABLED` | false |
| `FGLC_SUBSCRIPTION_BOOTSTRAP_ENABLED` | false |

Apply bloqueado em `APP_ENV=production|prod`.

## APIs

- `POST /platform/migrations/fglc-activation/dry-run`
- `POST /platform/migrations/fglc-activation/apply`
- `GET /platform/migrations/fglc-activation/report`
- `POST /platform/migrations/fglc-activation/validate`
- `POST /platform/migrations/fglc-activation/rollback`
- `GET /platform/migrations/fglc-activation/branding-preview`

CLI: `python -m app.modules.fglc_activation.cli dry-run|validate`

## Critérios para Fase 3.2

Só após dry-run limpo, apply validado em staging, login FGLC intacto, e aprovação explícita para **commercial backfill dry-run**.
