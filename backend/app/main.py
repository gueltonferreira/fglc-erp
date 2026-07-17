from contextlib import asynccontextmanager
import logging

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.v1.router import api_router
from app.core.config import settings
from app.platform.boot import bootstrap_platform
from app.platform.tenancy.middleware import TenantContextMiddleware

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    await bootstrap_platform(app)
    yield


def create_app() -> FastAPI:
    app = FastAPI(
        title=settings.app_name,
        description="Zentra Platform — multi-tenant real-estate ERP",
        version="1.0.0",
        lifespan=lifespan,
        docs_url="/docs",
        redoc_url="/redoc",
        openapi_url="/openapi.json",
    )

    # Tenant middleware outermost after CORS so every request has isolation context.
    app.add_middleware(TenantContextMiddleware)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
        expose_headers=["*"],
    )

    app.include_router(api_router, prefix="/api/v1")

    @app.get("/health", tags=["Health"])
    async def health_check() -> dict[str, str | dict[str, object]]:
        from app.core.auth_readiness import get_auth_health_snapshot
        from app.platform.tenancy.context import get_tenant_context

        ctx = get_tenant_context()
        auth = get_auth_health_snapshot()
        return {
            "status": "healthy" if auth.get("ready") else "degraded",
            "app": settings.app_name,
            "platform": "zentra",
            "client": settings.client_id,
            "tenant": ctx.slug if ctx else settings.default_tenant_slug,
            "auth": auth,
        }

    return app


app = create_app()
