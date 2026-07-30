# Phase 2.4 — Enforcement and Migration Prep Runbook

## Safe defaults (production FGLC)

```env
TENANT_FOUNDATIONS_ENABLED=false   # or omit → auto false in production
TENANT_ENFORCEMENT=off
ALLOW_DEFAULT_TENANT=true
MIGRATION_PREP_ENABLED=false       # recommended in production until staging UAT
```

## Staging soft mode (observation)

```env
TENANT_FOUNDATIONS_ENABLED=true
TENANT_ENFORCEMENT=soft
ALLOW_DEFAULT_TENANT=true
MIGRATION_PREP_ENABLED=true
```

Conflicts are logged; requests continue. Cross-tenant row access still denied.

## When to enable hard

Only after:

- [ ] Domain `tenant_id` backfill complete (future phase)
- [ ] Isolation tests green with 2 tenants in staging
- [ ] Soft mode observed without unexpected conflicts (recommended ≥7 days)
- [ ] Explicit approval

```env
TENANT_ENFORCEMENT=hard
```

## Dry-run inventory

```bash
# Platform admin token required
curl -H "Authorization: Bearer $TOKEN" \
  "$API/platform/migration-prep/dry-run"
```

Does **not** migrate data. Optional `?persist=true` writes only a `tenant_migration_statuses` dry-run row.

## Association planning

`POST /platform/migration-prep/associations` records a **planned** link. It does not:

- copy rows
- create GlobalUsers
- change passwords
- alter commercial tables

## Rollback

1. Set `TENANT_ENFORCEMENT=off`
2. Restart API
3. Confirm login `admin@fglc.com` and `/health`
