# Phase 2.3 — Tenant Selection Runbook

## Overview

Tenant selection allows a GlobalUser with multiple tenant memberships to choose which tenant context to operate in, and optionally switch between them.

## Endpoints

| Endpoint | Purpose |
|----------|---------|
| GET /auth/tenants | List tenants where user has active membership |
| POST /auth/select-tenant | Select tenant, get contextual tokens |
| POST /auth/switch-tenant | Switch to different tenant (requires flag) |
| GET /auth/session-context | Current session info |

## Flow

### Initial Tenant Selection
```
User authenticates (legacy or global)
    │
    ├── GET /auth/tenants → list of available tenants
    │
    ├── If single tenant → auto-select (future)
    │
    └── POST /auth/select-tenant { tenant_id }
         ├── Validate active membership
         ├── Validate tenant status (not terminated/suspended)
         ├── Resolve effective permissions
         └── Return access_token + refresh_token (scoped to tenant)
```

### Tenant Switching
```
POST /auth/switch-tenant { tenant_id }
    │
    ├── Check ALLOW_TENANT_SWITCHING flag → if false, deny
    ├── Validate membership in target tenant
    ├── Build new tokens for target tenant
    └── Return new access_token + refresh_token
```

## Feature Flags

- `ALLOW_TENANT_SWITCHING=false` (default): switch endpoint returns 403
- When false: no UI switcher, no route changes, single-tenant experience preserved

## Token Claims (prepared for future)

Current tokens already include `tenant_id` and `tenant_slug`. Future JWT will add:
- `membership_id`
- `token_version` (for revocation)
- `session_id`
- `auth_source` (legacy/global)

## Security

- Membership validation on every select/switch
- Tenant status checked (suspended → deny)
- User global status checked
- Token cannot elevate to another tenant without membership
- Cross-tenant role permissions not transferable

## Rollback

Set `ALLOW_TENANT_SWITCHING=false` — reverts to single-tenant behavior.
No data changes needed.
