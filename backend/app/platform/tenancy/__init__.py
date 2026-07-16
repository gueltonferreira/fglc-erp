"""Zentra tenancy package — context, resolution, scoping, middleware."""

from app.platform.tenancy.context import (
    TenantContext,
    clear_tenant_context,
    current_tenant_id,
    get_tenant_context,
    require_tenant_context,
    set_tenant_context,
    tenant_context,
)
from app.platform.tenancy.middleware import TenantContextMiddleware
from app.platform.tenancy.service import (
    TenantResolutionError,
    ensure_default_tenant,
    resolve_tenant,
    tenant_to_context,
)

__all__ = [
    'TenantContext',
    'TenantContextMiddleware',
    'TenantResolutionError',
    'clear_tenant_context',
    'current_tenant_id',
    'ensure_default_tenant',
    'get_tenant_context',
    'require_tenant_context',
    'resolve_tenant',
    'set_tenant_context',
    'tenant_context',
    'tenant_to_context',
]
