# 02 - Reference seed catalog (Phase 2.2)

## Seed entrypoint
`backend/app/modules/tenant_management/seed.py`

- `ensure_tenant_management_reference_seed(db: AsyncSession) -> dict`

The seed function is designed to be **idempotent** (safe to run multiple times).

## What is seeded (non-commercial reference data)
### 1. Platform RBAC catalog
The seed calls:
- `sync_rbac_catalog_async(db)`

This ensures platform-scoped global roles/permissions exist as reference catalog rows.

### 2. Subscription catalog (Starter / Professional / Enterprise)
Seeded plans:
- `starter`
- `professional`
- `enterprise`

For each plan, the seed also creates/updates:
- `plan_features` (base feature enablement)
- `plan_limits` (base limits and units)

Key settings (seed values):
- All plans are seeded as `status="active"`.
- `trial_days = 14`
- `billing_interval = "monthly"`
- `currency = "MZN"`
- `price.amount = 0.00` (architecture placeholder; billing is not implemented in this phase)

### Feature keys seeded
- `modules.crm`
- `modules.gis`
- `modules.approvals`
- `modules.api_access`

### Limit keys seeded
- `users.max` (unit: `users`)
- `storage.mb` (unit: `mb`)
- `documents.per_month` (unit: `docs`)
- `workflows.active` (unit: `workflows`)
- `api.requests_per_day` (unit: `requests/day`)
- `notifications.email_per_day` (unit: `emails/day`)
- `integrations.max` (unit: `integrations`)

Unlimited is represented by `limit_value = -1` for the `enterprise` plan in this phase.

## What is NOT seeded
- No tenant-specific data (no `tenant_id` records are created by this seed).
- No commercial/business workflows are initialized.

