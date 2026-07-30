# Phase 3.1 — Identity & Membership Inventory Report

## Inventário operacional (allowlist)

| Email | Role legacy | Role tenant alvo | Owner |
|-------|-------------|------------------|-------|
| admin@fglc.com | administrador | tenant_owner | sim |
| gueltonferreira@fglc.com | administrador | tenant_administrator | não |
| gerente@fglc.com | gerente | manager | não |
| comercial@fglc.com | comercial | commercial | não |
| caixa@fglc.com | caixa | cashier | não |

Excluído: `platform.admin@zentra.io` (platform role).

## Regras

- Normalizar e-mail (`strip().lower()`)
- Copiar `hashed_password` sem rehash
- Preservar `must_change_password`, `failed_login_attempts`, `locked_until`
- Não modificar `users` legacy
- Membership só para legacy activos
- Conflitos de e-mail / links ambíguos → bloqueiam apply

## Flags

Identity/membership bootstrap requerem flags explícitas + `MODE=apply` + ambiente não-produção.
