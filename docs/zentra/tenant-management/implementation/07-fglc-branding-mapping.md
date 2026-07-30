# Phase 3.1 — Branding FGLC vs Zentra

## Cadeia de resolução

1. `TenantBranding` (se existir e activo)
2. `company_settings` (assets/cores; nomes só se contiverem “FGLC”)
3. Defaults do client pack FGLC (`app.clients.fglc.branding`)
4. Fallback seguro FGLC ERP / `#1B4D3E`

Platform scope (`scope=platform` / slug `zentra`) → branding Zentra separado.

## Garantias

- Login FGLC não recebe logótipo/fundo Zentra via resolver
- Platform Zentra não recebe branding FGLC
- Cache keys devem incluir `tenant:{id}` vs `platform:zentra`
- Sem hardcode de branding Zentra nos adapters FGLC

## Preview API

`GET /platform/migrations/fglc-activation/branding-preview?scope=tenant|platform`
