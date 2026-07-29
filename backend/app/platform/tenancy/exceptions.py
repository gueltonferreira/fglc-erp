"""Tenant scoping and resolution exceptions."""

from __future__ import annotations


class TenantScopeViolation(Exception):
    """Raised when an entity belongs to a different tenant than the request context."""

    def __init__(self, message: str = 'Cross-tenant access denied', *, code: str = 'tenant_scope_violation'):
        self.code = code
        self.message = message
        super().__init__(message)


class TenantSpoofingError(Exception):
    """Raised when strict enforcement detects a tenant identity conflict."""

    def __init__(self, message: str, *, code: str = 'tenant_conflict', status_code: int = 403):
        self.message = message
        self.code = code
        self.status_code = status_code
        super().__init__(message)
