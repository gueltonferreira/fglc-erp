"""Serviço do mapa oficial do empreendimento."""

from __future__ import annotations

from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.development_map import DevelopmentMap
from app.models.real_estate import Development


class DevelopmentMapService:
    @staticmethod
    async def get_for_development(db: AsyncSession, development_id: UUID) -> DevelopmentMap | None:
        result = await db.execute(
            select(DevelopmentMap).where(
                DevelopmentMap.development_id == development_id,
                DevelopmentMap.deleted_at.is_(None),
                DevelopmentMap.is_active.is_(True),
            )
        )
        return result.scalar_one_or_none()

    @staticmethod
    async def ensure_for_development(
        db: AsyncSession,
        development_id: UUID,
        *,
        name: str | None = None,
        source_type: str = 'geojson',
    ) -> DevelopmentMap:
        existing = await DevelopmentMapService.get_for_development(db, development_id)
        if existing:
            return existing

        development = await db.get(Development, development_id)
        if not development or development.deleted_at is not None:
            raise ValueError('Empreendimento não encontrado')

        record = DevelopmentMap(
            development_id=development_id,
            name=name or f'Mapa — {development.name}',
            source_type=source_type,
            lot_match_field='registry_number',
            is_active=True,
        )
        db.add(record)
        await db.flush()
        return record

    @staticmethod
    async def register_reference_pdf(
        db: AsyncSession,
        development_id: UUID,
        *,
        file_path: str,
        notes: str | None = None,
    ) -> DevelopmentMap:
        record = await DevelopmentMapService.ensure_for_development(
            db,
            development_id,
            source_type='pdf_reference',
        )
        record.reference_file_path = file_path
        record.notes = notes
        await db.flush()
        return record

    @staticmethod
    async def mark_geometry_import(db: AsyncSession, development_map: DevelopmentMap) -> None:
        development_map.imported_at = datetime.now(UTC)
        development_map.source_type = 'geojson'
        await db.flush()
