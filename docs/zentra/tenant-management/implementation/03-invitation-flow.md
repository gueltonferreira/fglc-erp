# Phase 2.3 — Invitation Flow

## Overview

Tenant invitations allow admins to invite users by email. The system handles both new users (who need to create accounts) and existing GlobalUsers.

## Flow

```
Admin creates invitation
    │
    ├── Normalize email
    ├── Revoke any existing pending invitation (same email + tenant)
    ├── Generate secure token (32 bytes, URL-safe)
    ├── Store SHA-256 hash of token
    ├── Set expiry (72 hours)
    └── Return invitation + raw token

Invitee accepts (POST /auth/invitations/accept)
    │
    ├── Hash provided token, lookup invitation
    ├── Validate: status=pending, not expired
    ├── If GlobalUser exists (by email) → reuse
    ├── If not → create GlobalUser (requires password)
    ├── If membership exists → reactivate if inactive
    ├── If not → create membership (active)
    ├── Mark invitation accepted
    └── Return membership
```

## Security

- **Token storage**: Only SHA-256 hash stored; raw token sent once
- **Single-use**: Accepted/revoked/expired tokens cannot be reused
- **Resend**: Generates new token, old one becomes invalid
- **Expiry**: 72-hour window; expired tokens auto-mark on access attempt
- **No enumeration**: Error messages don't reveal whether email exists

## API

| Endpoint | Auth | Description |
|----------|------|-------------|
| POST /tenant/invitations | Yes | Create invitation |
| POST /tenant/invitations/:id/resend | Yes | New token, reset expiry |
| POST /tenant/invitations/:id/revoke | Yes | Cancel invitation |
| GET /tenant/invitations | Yes | List all for tenant |
| POST /auth/invitations/accept | No | Accept by token |

## Notifications

- Abstract `NotificationSender` interface
- `DevelopmentNotificationSender` logs to console
- Production implementation to be added later (email provider integration)

## States

| Status | Can Accept | Can Revoke | Can Resend |
|--------|-----------|-----------|-----------|
| pending | Yes | Yes | Yes |
| accepted | No | No | No |
| expired | No | No | No |
| revoked | No | No | No |
