# Phase 2.3 — Global Identity and Membership Implementation

## Overview

This phase implements the functional layer for global identity, memberships, invitations, tenant selection, and basic multi-company authorization. It builds on the database models from Phase 2.2.

## Architecture

```
┌──────────────────────────────────────────────────────────────────┐
│                     API Layer (FastAPI)                           │
├──────────────┬────────────────┬──────────────┬──────────────────┤
│ /identity/*  │ /tenant/members│ /tenant/inv  │ /auth/tenants    │
│              │                │              │ /auth/select-t   │
│              │                │              │ /auth/switch-t   │
└──────┬───────┴───────┬────────┴──────┬───────┴──────────┬───────┘
       │               │               │                  │
┌──────┴───────┐┌──────┴──────┐┌───────┴──────┐┌─────────┴──────┐
│GlobalUser    ││Membership   ││Invitation    ││TenantSelection │
│Service       ││Service      ││Service       ││Service         │
└──────────────┘└─────────────┘└──────────────┘└────────────────┘
       │               │               │                  │
┌──────┴───────────────┴───────────────┴──────────────────┴──────┐
│              DualIdentityService (FGLC compatibility)           │
└────────────────────────────────┬───────────────────────────────┘
                                 │
┌────────────────────────────────┴───────────────────────────────┐
│              MembershipRBACService (permissions)                │
└────────────────────────────────────────────────────────────────┘
```

## Components

### 1. GlobalUser Service
- `backend/app/modules/identity/services/global_user_service.py`
- Email normalization (lowercase, trim)
- Authentication with lockout (5 attempts, 30min)
- Status management (active, disabled)
- Soft delete support

### 2. Membership Service
- `backend/app/modules/identity/services/membership_service.py`
- CRUD operations for tenant memberships
- Owner management
- Access verification (checks user status, membership status, tenant status)
- Role assignment via MembershipRole

### 3. Invitation Service
- `backend/app/modules/identity/services/invitation_service.py`
- Token generation (32-byte URL-safe, stored as SHA-256 hash)
- 72-hour expiry
- Resend invalidates old token
- Accept creates GlobalUser if needed, creates/reactivates membership

### 4. Dual Identity Service
- `backend/app/modules/identity/services/dual_identity_service.py`
- Bridges legacy FGLC User ↔ GlobalUser via LegacyIdentityLink
- Controlled by `GLOBAL_IDENTITY_DUAL_READ` flag
- Provides membership resolution for legacy login

### 5. Membership RBAC Service
- `backend/app/modules/identity/services/membership_rbac_service.py`
- `get_membership_roles()` — active roles for membership
- `get_effective_tenant_permissions()` — permission codes (namespace.code)
- `membership_has_permission()` — permission check
- `require_membership()` — raises PermissionError if no active membership

### 6. Tenant Selection Service
- `backend/app/modules/identity/services/tenant_selection_service.py`
- Lists available tenants for a user
- Selects tenant and builds token context
- Tenant switching (behind ALLOW_TENANT_SWITCHING flag)

## Feature Flags

| Flag | Default | Purpose |
|------|---------|---------|
| `GLOBAL_IDENTITY_ENABLED` | true | Master switch |
| `GLOBAL_IDENTITY_DUAL_READ` | true | Read from GlobalUser via links |
| `GLOBAL_IDENTITY_DUAL_WRITE` | false | Write-through (future) |
| `GLOBAL_IDENTITY_LOGIN_ENABLED` | false | Direct GlobalUser login |
| `LEGACY_USER_FALLBACK_ENABLED` | true | Fallback to legacy auth |
| `REQUIRE_ACTIVE_MEMBERSHIP` | false | Enforce membership check |
| `ALLOW_TENANT_SWITCHING` | false | Enable /switch-tenant |

## API Endpoints

| Method | Path | Auth | Description |
|--------|------|------|-------------|
| GET | /identity/me | Yes | Current GlobalUser profile |
| PATCH | /identity/me | Yes | Update name/phone |
| GET | /identity/me/tenants | Yes | List my tenants |
| GET | /tenant/members | Yes | List tenant members |
| GET | /tenant/members/:id | Yes | Get member |
| POST | /tenant/members/:id/activate | Yes | Activate member |
| POST | /tenant/members/:id/suspend | Yes | Suspend member |
| POST | /tenant/members/:id/terminate | Yes | Terminate member |
| PUT | /tenant/members/:id/roles | Yes | Update roles |
| GET | /tenant/invitations | Yes | List invitations |
| POST | /tenant/invitations | Yes | Create invitation |
| POST | /tenant/invitations/:id/resend | Yes | Resend invitation |
| POST | /tenant/invitations/:id/revoke | Yes | Revoke invitation |
| POST | /auth/invitations/accept | No | Accept invitation |
| GET | /auth/tenants | Yes | Available tenants |
| POST | /auth/select-tenant | Yes | Select tenant |
| POST | /auth/switch-tenant | Yes | Switch tenant |
| GET | /auth/session-context | Yes | Session info |

## Migration

- **041**: `legacy_identity_links` table with unique constraint on (source, legacy_user_id)

## FGLC Compatibility

- Legacy login continues unchanged
- Dual-read layer only activates when identity link exists
- No automatic data creation without dual-write flag
- All existing RBAC checks preserved
