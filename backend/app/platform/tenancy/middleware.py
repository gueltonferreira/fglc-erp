"""ASGI middleware that establishes tenant context for every request."""

from __future__ import annotations

import logging
from uuid import UUID

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse, Response

from app.core.config import settings
from app.core.database import AsyncSessionLocal
from app.platform.tenancy.context import clear_tenant_context, set_tenant_context
from app.platform.tenancy.service import (
    TenantResolutionError,
    resolve_tenant,
    tenant_to_context,
)

logger = logging.getLogger(__name__)

HEADER_TENANT_SLUG = 'X-Tenant-Slug'
HEADER_TENANT_ID = 'X-Tenant-Id'


class TenantContextMiddleware(BaseHTTPMiddleware):
    """Resolve tenant from headers → query → fallback slug → bootstrap FGLC.

    Does not require auth. Authenticated routes later enforce that the JWT
    tenant matches the resolved context.
    """

    async def dispatch(self, request: Request, call_next) -> Response:
        slug = (request.headers.get(HEADER_TENANT_SLUG) or '').strip().lower() or None
        raw_id = (request.headers.get(HEADER_TENANT_ID) or '').strip() or None
        query_slug = (request.query_params.get('tenant') or '').strip().lower() or None
        tenant_id: UUID | None = None
        if raw_id:
            try:
                tenant_id = UUID(raw_id)
            except ValueError:
                return JSONResponse(
                    status_code=400,
                    content={'detail': f'Invalid {HEADER_TENANT_ID} header'},
                )

        try:
            async with AsyncSessionLocal() as db:
                tenant = await resolve_tenant(
                    db,
                    slug=slug or query_slug,
                    tenant_id=tenant_id,
                    fallback_slug=settings.default_tenant_slug,
                )
                await db.commit()
                ctx = tenant_to_context(tenant)
        except TenantResolutionError as exc:
            return JSONResponse(status_code=exc.status_code, content={'detail': exc.message})

        token = set_tenant_context(ctx)
        request.state.tenant = ctx
        try:
            return await call_next(request)
        finally:
            clear_tenant_context()
            del token
