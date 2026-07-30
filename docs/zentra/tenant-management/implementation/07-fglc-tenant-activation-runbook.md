# Phase 3.1 — FGLC Tenant Activation Runbook

## Defaults seguros

```env
FGLC_TENANT_ACTIVATION_ENABLED=true   # auto false em production se omitido
FGLC_TENANT_ACTIVATION_MODE=dry_run
FGLC_IDENTITY_LINKING_ENABLED=false
FGLC_MEMBERSHIP_BOOTSTRAP_ENABLED=false
FGLC_SUBSCRIPTION_BOOTSTRAP_ENABLED=false
TENANT_ENFORCEMENT=off
GLOBAL_IDENTITY_LOGIN_ENABLED=false
REQUIRE_ACTIVE_MEMBERSHIP=false
ALLOW_TENANT_SWITCHING=false
```

## Dry-run

```bash
cd backend && .venv/bin/python -m app.modules.fglc_activation.cli dry-run
# ou API platform com permission platform.tenants.manage
```

Confirmar: `persisted=false`, `conflicts=[]`, `commercial_tables_touched=false`.

## Apply (staging apenas)

```env
FGLC_TENANT_ACTIVATION_MODE=apply
FGLC_IDENTITY_LINKING_ENABLED=true
FGLC_MEMBERSHIP_BOOTSTRAP_ENABLED=true
FGLC_SUBSCRIPTION_BOOTSTRAP_ENABLED=true
APP_ENV=staging   # nunca production
```

Depois: `validate` + login legacy admin/gerente/comercial/caixa.

## Rollback

`POST .../rollback` remove apenas IDs no journal `metadata.fglc_activation_bootstrap`.  
Não apaga dados preexistentes nem toca tabelas comerciais.

## Proibições

- Sem backfill comercial nesta fase
- Sem activar enforcement
- Sem desactivar login legado
- Sem alterar passwords
