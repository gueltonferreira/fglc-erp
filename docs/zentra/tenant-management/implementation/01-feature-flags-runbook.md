# 01 — Feature Flags Runbook (Phase 2.1)

Todas as flags são **reversíveis** via variáveis de ambiente. Produção **não** altera valores automaticamente.

---

## Flags

| Flag | Env var | Default dev/staging | Default prod | Dependências |
|------|---------|---------------------|--------------|--------------|
| Foundations master | `TENANT_FOUNDATIONS_ENABLED` | `true` (auto se `APP_ENV≠production`) | `false` (auto) | Nenhuma |
| Enforcement | `TENANT_ENFORCEMENT` | `off` | `off` | Requer foundations; valores `off\|soft\|hard` (Phase 2.4) |
| Default tenant fallback | `ALLOW_DEFAULT_TENANT` | `true` | `true` | Usado quando enforcement off |
| Legacy FGLC auth | `ALLOW_LEGACY_FGLC_AUTH` | `true` | `true` | Reservado para fase auth |
| Require header | `REQUIRE_TENANT_HEADER` | `false` | `false` | Requer foundations |
| Require JWT match | `REQUIRE_TENANT_CLAIM_MATCH` | `false` | `false` | Requer foundations; activa block em conflitos JWT |
| Strict mode | `TENANT_STRICT_MODE` | `false` | `false` | Requer foundations; block fallback implícito e conflitos |
| Migration prep | `MIGRATION_PREP_ENABLED` | `true` | `false` recomendado | Dry-run APIs; nunca backfill |
| Commercial readiness | `COMMERCIAL_TENANCY_READINESS_ENABLED` | `false` | `false` | Status/catalog adapters; nunca wiring/backfill (Phase 2.6) |
| FGLC activation | `FGLC_TENANT_ACTIVATION_ENABLED` | `true` (auto se ≠prod) | `false` (auto) | Phase 3.1 platform activation APIs |
| FGLC activation mode | `FGLC_TENANT_ACTIVATION_MODE` | `dry_run` | `dry_run` | `apply` só staging explícito |
| FGLC identity linking | `FGLC_IDENTITY_LINKING_ENABLED` | `false` | `false` | GlobalUser + LegacyIdentityLink bootstrap |
| FGLC membership bootstrap | `FGLC_MEMBERSHIP_BOOTSTRAP_ENABLED` | `false` | `false` | TenantMembership bootstrap |
| FGLC subscription bootstrap | `FGLC_SUBSCRIPTION_BOOTSTRAP_ENABLED` | `false` | `false` | Plano interno + subscription |
| Commercial backfill | `COMMERCIAL_BACKFILL_ENABLED` | `true` (auto se ≠prod) | `false` (auto) | Phase 3.2 dry-run APIs |
| Commercial backfill mode | `COMMERCIAL_BACKFILL_MODE` | `dry_run` | `dry_run` | Apply never enabled in 3.2 |
| Commercial backfill allow apply | `COMMERCIAL_BACKFILL_ALLOW_APPLY` | `false` (hard) | `false` | Always blocked in Phase 3.2 |
| Commercial backfill strict | `COMMERCIAL_BACKFILL_STRICT_VALIDATION` | `true` | `true` | Orphans → NO-GO |
| Commercial backfill batch | `COMMERCIAL_BACKFILL_BATCH_SIZE` | `500` | `500` | Future apply estimate only |

### Comportamento combinado

```
should_block_on_conflict = strict_mode OR require_tenant_claim_match OR enforcement_hard
```

- `soft`: conflitos **registados** (log + métrica), request continua.
- `hard`: resposta 401/403 genérica.
- Boolean legado `true` → `hard`; `false` → `off`.

Quando `should_block_on_conflict=false`: conflitos são **registados** (log + métrica), request continua (FGLC compatível).

Quando `true`: resposta 401/403 genérica, sem revelar outros tenants.

---

## Configuração por ambiente

### Desenvolvimento / staging (recomendado Phase 2.1)

```env
TENANT_FOUNDATIONS_ENABLED=true
TENANT_ENFORCEMENT=false
ALLOW_DEFAULT_TENANT=true
ALLOW_LEGACY_FGLC_AUTH=true
REQUIRE_TENANT_HEADER=false
REQUIRE_TENANT_CLAIM_MATCH=false
TENANT_STRICT_MODE=false
```

### Produção FGLC (até validação completa)

```env
# Omitir TENANT_FOUNDATIONS_ENABLED → false automático quando APP_ENV=production
TENANT_ENFORCEMENT=false
ALLOW_DEFAULT_TENANT=true
ALLOW_LEGACY_FGLC_AUTH=true
```

Para activar foundations em produção (apenas após validação):

```env
TENANT_FOUNDATIONS_ENABLED=true
TENANT_ENFORCEMENT=false   # manter false até critérios abaixo
```

---

## Plano de remoção (futuro)

| Flag | Remover quando |
|------|----------------|
| `ALLOW_DEFAULT_TENANT` | Todos os clientes resolvem tenant explicitamente |
| `ALLOW_LEGACY_FGLC_AUTH` | Global identity + membership activos |
| `TENANT_FOUNDATIONS_ENABLED` | Resolver foundation torna-se único caminho (sem legacy middleware) |

---

## Rollback de emergência

1. `TENANT_FOUNDATIONS_ENABLED=false` → middleware legacy imediato
2. Reiniciar workers uvicorn
3. Verificar `/health` → `tenant: fglc`
4. Verificar login `admin@fglc.com`

Tempo estimado: < 2 min (restart only, sem migration).

---

## Critérios para `TENANT_ENFORCEMENT=true`

- [ ] Backfill `tenant_id` completo em todas as tabelas comerciais
- [ ] Query scoping aplicado e testado em staging
- [ ] Zero fallbacks silenciosos em logs de staging (7 dias)
- [ ] Testes de isolamento cross-tenant verdes
- [ ] Runbook de rollback executado em staging
- [ ] Aprovação explícita — **NO-GO** para segundo tenant real antes disto
