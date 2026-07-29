# Phase 2.3 — Dual Identity Runbook

## Overview

The dual identity layer bridges FGLC's legacy `User` model with the new `GlobalUser` and `TenantMembership` system without disrupting existing operations.

## Strategy: Dual-Read

1. **Default state**: `GLOBAL_IDENTITY_DUAL_READ=true`, `GLOBAL_IDENTITY_DUAL_WRITE=false`
2. Legacy login operates normally via `User` table
3. After legacy auth succeeds, system checks for `LegacyIdentityLink`
4. If link exists → resolve `GlobalUser` → check `TenantMembership`
5. If no link → continue in pure legacy mode (no error)

## Feature Flags

| Flag | Dev | Staging | Production |
|------|-----|---------|------------|
| `GLOBAL_IDENTITY_ENABLED` | true | true | true |
| `GLOBAL_IDENTITY_DUAL_READ` | true | true | false (until links exist) |
| `GLOBAL_IDENTITY_DUAL_WRITE` | false | false | false |
| `GLOBAL_IDENTITY_LOGIN_ENABLED` | false | false | false |
| `LEGACY_USER_FALLBACK_ENABLED` | true | true | true |
| `REQUIRE_ACTIVE_MEMBERSHIP` | false | false | false |

## Identity Linking

### LegacyIdentityLink Table
- `legacy_source`: always "fglc" for FGLC users
- `legacy_user_id`: FK to FGLC `users.id`
- `global_user_id`: FK to `global_users.id`
- `tenant_id`: FK to `tenants.id`
- Unique: (legacy_source, legacy_user_id)

### Linking Process (future)
1. Admin triggers link for a user
2. System matches by normalized email
3. Creates `LegacyIdentityLink` with status "active"
4. Creates/ensures `TenantMembership`
5. Audit logged

### No backfill in this phase
- Links are created on-demand or by future admin tooling
- No bulk migration of existing FGLC users

## Login Flow with Dual-Read

```
FGLC Login Request
    │
    ├── Legacy auth (User table) → success/fail
    │
    ├── If success AND dual_read enabled:
    │     ├── Find LegacyIdentityLink for this user
    │     ├── If link found → resolve GlobalUser
    │     │     ├── Check user status (active?)
    │     │     └── Find TenantMembership for FGLC tenant
    │     └── If no link → continue (legacy-only mode)
    │
    └── Build token response (unchanged format)
```

## Rollback

1. Set `GLOBAL_IDENTITY_DUAL_READ=false`
2. All identity resolution reverts to pure legacy
3. No data loss — links remain in DB but unused
4. No migration rollback needed (table can stay)

## Criteria for Enabling Login

Before setting `GLOBAL_IDENTITY_LOGIN_ENABLED=true`:
- All FGLC users must be linked
- TenantMemberships must exist for all active users
- Legacy fallback must be tested
- Token format validated
- RBAC permissions mapped

## Risks

| Risk | Mitigation |
|------|-----------|
| Link mismatch | Unique constraint prevents duplicates |
| Email normalization drift | Service always normalizes consistently |
| Missing membership | Fallback to legacy when flag enabled |
| Stale link | Status field allows deactivation |
