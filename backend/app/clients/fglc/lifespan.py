"""FGLC lifespan hooks — client-specific startup work."""

from __future__ import annotations

import logging

from fastapi import FastAPI

logger = logging.getLogger(__name__)


async def on_startup_early(app: FastAPI) -> None:
    """Sync Vila Cumbula GIS before shared catalog seeds (legacy order)."""
    del app  # reserved for future app-state injection
    from app.core.database import AsyncSessionLocal
    from app.clients.fglc.vila_cumbula.sync import ensure_vila_cumbula_gis

    async with AsyncSessionLocal() as db:
        result = await ensure_vila_cumbula_gis(db)
        if result and not result.get('skipped'):
            await db.commit()
            logger.info('Vila Cumbula GIS sincronizado: %s', result)
