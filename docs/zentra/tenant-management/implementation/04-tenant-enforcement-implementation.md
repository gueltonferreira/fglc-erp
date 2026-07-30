# Phase 2.4 — Tenant Enforcement and FGLC Migration Preparation

## Overview

Infrastructure only: enforcement modes (`off|soft|hard`), tenant isolation helpers for new services, and **dry-run** migration preparation. **No commercial data migration, no user backfill, no password changes.**

## Enforcement modes

| Mode | Env | Conflicts | Data isolation |
|------|-----|-----------|----------------|
| `off` (default) | `TENANT_ENFORCEMENT=off` | log only (unless strict/claim-match) | filters available |
| `soft` | `TENANT_ENFORCEMENT=soft` | log + metric, **do not block** | filters mandatory; cross-tenant still denied |
| `hard` | `TENANT_ENFORCEMENT=hard` | **block** 401/403 | filters mandatory |

Backward compat: boolean `true` → `hard`, `false` → `off`.

```
should_block_on_conflict = strict_mode OR require_tenant_claim_match OR enforcement_hard
```

## Components

| Path | Role |
|------|------|
| `platform/tenancy/enforcement.py` | Mode parse + scope mismatch recording |
| `platform/tenancy/scoping.py` | `apply_tenant_scope`, `require_tenant_match` (always isolates) |
| `modules/tenant_management/migration_prep/inventory.py` | Static catalogue of tables with/without `tenant_id` |
| `modules/tenant_management/migration_prep/checksum.py` | Dry-run counts + SHA-256 checksum |
| `modules/tenant_management/migration_prep/association_service.py` | Planned entity↔tenant associations |
| `models/tenant_entity_association.py` | Prep table (empty until planned) |
| `api/migration_prep_router.py` | Platform dry-run APIs |

## Migration

- **042** — `tenant_entity_associations` (reversible). No commercial schema changes.

## Flags

| Flag | Default | Notes |
|------|---------|-------|
| `TENANT_ENFORCEMENT` | `off` | `off\|soft\|hard` |
| `MIGRATION_PREP_ENABLED` | `true` (dev) | Dry-run APIs; never implies backfill |

## APIs (platform permission required)

- `GET /platform/migration-prep/inventory`
- `GET /platform/migration-prep/dry-run`
- `GET /platform/migration-prep/enforcement-status`
- `POST /platform/migration-prep/associations`
- `GET /platform/migration-prep/associations`

## Explicit non-goals

- No FGLC user mass migration
- No GlobalUser auto-creation
- No password changes
- No commercial backfill (`lots`, `contracts`, `payments`, …)
- No production deploy / push

## Rollback

1. `TENANT_ENFORCEMENT=off`
2. Optionally `MIGRATION_PREP_ENABLED=false`
3. `alembic downgrade 041` if association table must be removed
