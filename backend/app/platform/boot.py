"""Zentra Platform boot sequence.

Order:
1. Database readiness
2. Ensure bootstrap tenant (FGLC)
3. Platform approval handlers
4. Client early hooks (extension point)
5. Approval catalog + company seeds
6. Client late hooks
7. Startup validation suite
"""

from __future__ import annotations

import logging

from fastapi import FastAPI

from app.core.schema_sync import ensure_database_ready
from app.core.startup_validation import run_startup_validation_suite
from app.platform.plugins import ExtensionPoint, invoke_hooks
from app.platform.registry import get_active_client_id, load_client_pack
from app.platform.tenancy.context import tenant_context
from app.platform.tenancy.service import ensure_default_tenant, tenant_to_context

logger = logging.getLogger(__name__)


async def bootstrap_platform(app: FastAPI) -> None:
    await ensure_database_ready()

    from app.core.database import AsyncSessionLocal

    async with AsyncSessionLocal() as db:
        tenant = await ensure_default_tenant(db)
        await db.commit()
        ctx = tenant_to_context(tenant)

    with tenant_context(ctx):
        from app.modules.approvals.services.handlers import register_approval_handlers

        register_approval_handlers()
        logger.info('Approval Engine handlers registados')

        pack = load_client_pack()
        await invoke_hooks(ExtensionPoint.STARTUP_EARLY, app)

        async with AsyncSessionLocal() as db:
            from app.modules.approvals.seed import ensure_approval_catalog

            catalog = await ensure_approval_catalog(db)
            await db.commit()
            logger.info('Approval Engine catalog: %s', catalog)

        async with AsyncSessionLocal() as db:
            from app.modules.company.services.company_settings_service import (
                CompanySettingsService,
            )

            row = await CompanySettingsService.ensure_seeded(db)
            await db.commit()
            logger.info('Company settings seeded: %s', row.legal_name)

        if pack is not None and pack.on_startup is not None:
            await pack.on_startup(app)
        await invoke_hooks(ExtensionPoint.STARTUP, app)

        await run_startup_validation_suite(app)

    logger.info(
        'Zentra Platform bootstrap complete (client=%s tenant=%s)',
        get_active_client_id(),
        ctx.slug,
    )
