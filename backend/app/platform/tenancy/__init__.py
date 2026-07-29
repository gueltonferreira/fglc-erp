"""Zentra tenancy package — context, resolution, scoping, middleware."""

from app.platform.tenancy.context import (
    TenantContext,
    clear_tenant_context,
    current_tenant_id,
    enrich_tenant_context,
    get_current_tenant,
    get_current_tenant_id,
    get_tenant_context,
    is_platform_context,
    require_current_tenant,
    require_tenant_context,
    reset_tenant_context,
    set_tenant_context,
    tenant_context,
)
from app.platform.tenancy.exceptions import TenantScopeViolation, TenantSpoofingError
from app.platform.tenancy.middleware import TenantContextMiddleware
from app.platform.tenancy.resolver import (
    HEADER_TENANT_ID,
    HEADER_TENANT_SLUG,
    ResolutionSource,
    resolve_tenant_foundation,
)
from app.platform.tenancy.scoping import (
    apply_tenant_filter,
    apply_tenant_scope,
    assert_same_tenant,
    reject_payload_tenant_override,
    require_tenant_match,
)
from app.platform.tenancy.service import (
    TenantResolutionError,
    ensure_default_tenant,
    resolve_tenant,
    tenant_to_context,
)

__all__ = [
    'HEADER_TENANT_ID',
    'HEADER_TENANT_SLUG',
    'ResolutionSource',
    'TenantContext',
    'TenantContextMiddleware',
    'TenantResolutionError',
    'TenantScopeViolation',
    'TenantSpoofingError',
    'apply_tenant_filter',
    'apply_tenant_scope',
    'assert_same_tenant',
    'clear_tenant_context',
    'current_tenant_id',
    'enrich_tenant_context',
    'ensure_default_tenant',
    'get_current_tenant',
    'get_current_tenant_id',
    'get_tenant_context',
    'is_platform_context',
    'reject_payload_tenant_override',
    'require_current_tenant',
    'require_tenant_match',
    'require_tenant_context',
    'resolve_tenant',
    'resolve_tenant_foundation',
    'reset_tenant_context',
    'set_tenant_context',
    'tenant_context',
    'tenant_to_context',
]
