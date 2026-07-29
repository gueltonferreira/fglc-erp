# 02 - Database model implementation (Tenant Management platform tables)

## Scope
This document records what was implemented for **FASE 2.2 (TENANT MANAGEMENT DATABASE MODEL)**: the **platform data model** needed for tenant management, global identity, memberships, plans/subscriptions, branding/domains, provisioning/migrations tracking, and immutable auditing.

Physical schema changes are limited to:
1. Extending the existing `tenants` table (core bootstrap tenant consistency and the tenant lifecycle/status fields).
2. Creating new platform tables under tenant-management naming (`global_users`, `tenant_*`, `subscription_*`, `platform_audit_logs`, etc).

No commercial tables are migrated/rewritten in this phase.

## Implemented models (minimum required set)
The following ORM entities are implemented and imported into `app.models.__all__`:

- `Tenant` (extends existing `tenants`)
- `TenantDomain`
- `TenantBranding`
- `TenantSettings`
- `TenantStatusHistory`
- `GlobalUser`
- `TenantMembership`
- `TenantInvitation`
- `PlatformRole` / `PlatformPermission` / `PlatformRolePermission` (consolidation of existing RBAC tables as platform-scoped principals)
- `TenantRole`
- `TenantPermission`
- `TenantRolePermission`
- `MembershipRole`
- `SubscriptionPlan`
- `PlanFeature`
- `PlanLimit`
- `Subscription`
- `TenantFeatureOverride`
- `TenantLimitOverride`
- `TenantUsage`
- `TenantProvisioningJob`
- `TenantMigrationStatus`
- `SupportSession`
- `ImpersonationSession`
- `PlatformAuditLog`
- `SecurityEvent`

## Enums
All runtime status/type values are centralized in `backend/app/models/tenant_management_enums.py`.

The database uses explicit CHECK constraints derived from these enums (e.g. tenant status, domain verification/ssl status, subscription statuses, provisioning/migration statuses, etc).

## Tables created / extended
### Extended
- `tenants` (added columns: `legal_name`, `public_id`, `status`, `country_code`, `timezone`, `locale`, `currency`, `plan_id`, `activated_at`, `suspended_at`, `terminated_at`, tenant metadata + `version`)

### Created
- `tenant_domains`
- `tenant_branding`
- `tenant_settings`
- `tenant_status_history`

- `global_users`
- `tenant_memberships`
- `tenant_invitations`
- `tenant_roles`
- `tenant_permissions`
- `tenant_role_permissions`
- `membership_roles`

- `subscription_plans`
- `plan_features`
- `plan_limits`
- `subscriptions`
- `tenant_feature_overrides`
- `tenant_limit_overrides`

- `tenant_usage`
- `tenant_provisioning_jobs`
- `tenant_migration_statuses`
- `support_sessions`
- `impersonation_sessions`
- `platform_audit_logs`
- `security_events`

## Key constraints and triggers
### Tenant core (`tenants`)
- Unique constraints:
  - `uq_tenants_slug`
  - `uq_tenants_public_id`
- CHECK constraints for:
  - valid `status` values
  - coherence between status and timestamps (`terminated_at`, `suspended_at`)
- Trigger:
  - `trg_tenants_block_terminated_to_active` prevents changing from `TERMINATED` directly back to `ACTIVE`.
- Bootstrap consistency:
  - The `fglc` tenant is updated in migration so its `public_id` is deterministic (`'fglc'`), while other tenants get unique values via `gen_random_uuid()` expression on `public_id` default.

### Tenant domains (`tenant_domains`)
- Unique constraint on `host` (`uq_tenant_domains_host`).
- CHECK constraints:
  - `kind` in `('subdomain', 'custom')`
  - `ssl_status` in permitted set
  - `verification_status` in permitted set
- Trigger:
  - `tenant_domains_normalize_and_validate_host()` lowercases and rejects schemes/paths/ports in `host`.
- Indexing:
  - `ix_tenant_domains_host`
  - primary-domain enforcement uses a partial unique index (`uq_tenant_domains_primary_per_tenant`).

### Memberships (`tenant_memberships`)
- Unique `(tenant_id, global_user_id)` (`uq_tenant_memberships_tenant_user`).
- Owner restriction:
  - partial unique index for single active owner per tenant.

### RBAC isolation (tenant-scoped)
- `tenant_role_permissions_block_cross_tenant()` trigger blocks references where the `tenant_role` and `tenant_permission` do not belong to the same `tenant_id`.
- `membership_roles_block_cross_tenant()` trigger blocks references where membership and role do not belong to the same tenant.

### Subscription uniqueness
- Partial unique index ensures **only one active/trial** subscription per tenant:
  - `uq_subscriptions_one_active_per_tenant`

### Overrides
- Feature and limit overrides use uniqueness:
  - `tenant_feature_overrides`: unique `(tenant_id, feature_key, source)`
  - `tenant_limit_overrides`: unique `(tenant_id, limit_key, source)`

### Immutable audit (append-only)
- `platform_audit_logs_block_update_delete()` trigger blocks UPDATE/DELETE on `platform_audit_logs`.

### Support / impersonation validity
- `support_sessions_block_expired_active()` trigger prevents creating/updating an `ACTIVE` support session when `expires_at <= now()`.
- `impersonation_sessions_block_if_support_invalid()` trigger ensures impersonation can only be `ACTIVE` while the linked support session is valid and not expired.

## ORM compatibility notes (blueprint deviations)
- SQLAlchemy reserved keyword `metadata`:
  - ORM attributes were renamed to `tenant_metadata`, `status_history_metadata`, etc, while the DB column name remains `metadata`.
  - This preserves blueprint column intent while avoiding SQLAlchemy Declarative errors.
- Branding/settings modeling decision:
  - `TenantBranding` and `TenantSettings` are implemented as dedicated tables (`tenant_branding`, `tenant_settings`) in this phase (instead of reusing/fully evolving `company_settings`).

## Seeds (reference catalog)
This phase provides idempotent reference seeds for:
1. Platform RBAC catalog (via `sync_rbac_catalog_async`)
2. Subscription catalog:
   - `starter`, `professional`, `enterprise`
   - their base features and limits

See:
- `docs/zentra/tenant-management/implementation/02-reference-seed-catalog.md`

## Migrations used in this phase
- `backend/alembic/versions/038_tenant_management_database_model_core.py`
- `backend/alembic/versions/039_tenant_management_database_model_identity_rbac_plans.py`
- `backend/alembic/versions/040_tenant_management_database_model_usage_provisioning_support_audit.py`

## Compatibility guarantees
- No commercial tables are altered by these migrations (only new platform tables + columns on `tenants`).
- FGLC authentication/middleware runtime remains functionally compatible because these tables are platform-scoped and are not yet wired to replace existing commercial flows in production runtime.

## Rollback strategy
Rollback is implemented via Alembic downgrade to prior revisions (see runbook).
Downgrade preserves no data safety guarantees for platform tables beyond schema removal (this is a schema-level rollback, not a data migration).
See:
- `docs/zentra/tenant-management/implementation/02-database-migration-runbook.md`

