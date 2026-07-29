# Phase 2.3 — Global Identity and Membership Test Report

## Summary

- **Total tests**: 37
- **Passed**: 37
- **Failed**: 0
- **Test file**: `backend/tests/test_global_identity_membership.py`

## Test Coverage

### GlobalUser Service (tests 1-10)
1. Email normalization on create
2. Unique email constraint
3. Case-insensitive email lookup
4. Authentication success
5. Authentication with wrong password
6. Lockout after max failed attempts
7. Locked user cannot authenticate
8. Suspend user
9. Suspended user cannot authenticate
10. Unlock user

### Membership Service (tests 11-16)
11. Create membership
12. Unique membership per tenant constraint
13. User can belong to multiple tenants
14. Inactive membership denies access
15. Globally suspended user has no tenant access
16. Terminated membership

### RBAC Isolation (tests 17-20)
17. Cross-tenant role assignment blocked by DB trigger
18. Get effective permissions
19. Membership has permission check
20. Require membership raises on missing

### Invitation Flow (tests 21-26)
21. Create invitation
22. Accept invitation creates user
23. Accept with existing user
24. Expired invitation rejected
25. Revoked invitation rejected
26. Resend invalidates old token

### Identity Linking (tests 27-30)
27. Link identity
28. Unique link per source/user constraint
29. Get global user for legacy
30. Dual-read disabled returns None

### Tenant Selection (tests 31-33)
31. List available tenants
32. Select tenant without membership raises
33. Switch tenant disabled raises

### JWT and Flags (tests 34-35)
34. Build tenant tokens
35. Feature flags all accessible

### Additional (tests 36-37)
36. Soft delete user
37. Mark email verified

## Compatibility

- Phase 2.2 tests: **10 passed** (no regression)
- Migration cycle: upgrade → downgrade → upgrade verified
- FGLC login: preserved (not altered)
