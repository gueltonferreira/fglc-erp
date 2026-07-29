"""ASGI middleware that establishes tenant context for every request."""

from __future__ import annotations

import logging
from uuid import UUID

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse, Response

from app.core.config import settings
from app.core.database import AsyncSessionLocal
from app.core import tenant_flags
from app.platform.tenancy.context import clear_tenant_context, set_tenant_context
from app.platform.tenancy.exceptions import TenantSpoofingError
from app.platform.tenancy.resolver import (
    HEADER_TENANT_ID,
    HEADER_TENANT_SLUG,
    resolve_tenant_foundation,
    trace_to_context,
)
from app.platform.tenancy.service import (
    TenantResolutionError,
    resolve_tenant,
    tenant_to_context,
)

logger = logging.getLogger(__name__)


class TenantContextMiddleware(BaseHTTPMiddleware):
    """Resolve tenant per request.

    When ``TENANT_FOUNDATIONS_ENABLED`` is false, uses the legacy resolver
    (headers → query → default FGLC slug) for full backward compatibility.
    """

    async def dispatch(self, request: Request, call_next) -> Response:
        if tenant_flags.foundations_enabled():
            return await self._dispatch_foundations(request, call_next)
        return await self._dispatch_legacy(request, call_next)

    async def _dispatch_legacy(self, request: Request, call_next) -> Response:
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

    async def _dispatch_foundations(self, request: Request, call_next) -> Response:
        token = None
        try:
            async with AsyncSessionLocal() as db:
                trace = await resolve_tenant_foundation(db, request)
                await db.commit()
                ctx = trace_to_context(trace)
            token = set_tenant_context(ctx)
            request.state.tenant = ctx
            request.state.tenant_resolution = trace
            return await call_next(request)
        except TenantResolutionError as exc:
            return JSONResponse(status_code=exc.status_code, content={'detail': exc.message})
        except TenantSpoofingError as exc:
            return JSONResponse(status_code=exc.status_code, content={'detail': exc.message})
        finally:
            clear_tenant_context()
            if token is not None:
                del token
