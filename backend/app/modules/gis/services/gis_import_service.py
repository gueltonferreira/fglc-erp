"""Importação de geometrias GIS com associação exacta a lot.id."""

from __future__ import annotations

from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.real_estate import Development, Lot
from app.modules.gis.services.development_map_service import DevelopmentMapService
from app.modules.gis.services.geometry import (
    detect_coordinate_system,
    enrich_coordinates_with_wgs84,
    parse_geojson_feature_collection,
)


class GisImportService:
    @staticmethod
    def _extract_lot_keys(feature: dict) -> dict:
        props = feature.get('properties') or {}
        return {
            'lot_id': props.get('lot_id') or props.get('lotId') or props.get('id'),
            'code': feature.get('code') or props.get('code') or props.get('Código') or props.get('codigo'),
            'lot_number': props.get('lot_number') or props.get('numero') or props.get('número') or props.get('Lote'),
            'block': props.get('block') or props.get('quadra') or props.get('Quadra') or props.get('bloco'),
        }

    @staticmethod
    async def _resolve_lot(
        db: AsyncSession,
        *,
        development_id: UUID,
        keys: dict,
    ) -> Lot | None:
        lot_id = keys.get('lot_id')
        if lot_id:
            try:
                parsed_id = UUID(str(lot_id))
            except ValueError:
                parsed_id = None
            if parsed_id:
                lot = await db.get(Lot, parsed_id)
                if lot and lot.development_id == development_id and lot.deleted_at is None:
                    return lot

        code = keys.get('code')
        if code:
            result = await db.execute(
                select(Lot).where(
                    Lot.development_id == development_id,
                    Lot.registry_number == str(code).strip(),
                    Lot.deleted_at.is_(None),
                )
            )
            lot = result.scalar_one_or_none()
            if lot:
                return lot

        lot_number = keys.get('lot_number')
        block = keys.get('block')
        if lot_number and block:
            result = await db.execute(
                select(Lot).where(
                    Lot.development_id == development_id,
                    Lot.lot_number == str(lot_number).strip(),
                    Lot.block == str(block).strip(),
                    Lot.deleted_at.is_(None),
                )
            )
            lot = result.scalar_one_or_none()
            if lot:
                return lot

        if lot_number:
            result = await db.execute(
                select(Lot).where(
                    Lot.development_id == development_id,
                    Lot.lot_number == str(lot_number).strip(),
                    Lot.deleted_at.is_(None),
                )
            )
            return result.scalar_one_or_none()

        return None

    @staticmethod
    async def import_geojson(
        db: AsyncSession,
        *,
        development_id: UUID,
        feature_collection: dict,
    ) -> dict:
        features = parse_geojson_feature_collection(feature_collection)
        updated = 0
        not_found: list[str] = []
        matched_ids: list[str] = []

        development = await db.get(Development, development_id)
        gis_config = development.gis_config if development else None

        if features and development:
            first_ring = None
            for feature in features:
                geom = feature.get('geometry') or {}
                inner = geom.get('geometry') if isinstance(geom.get('geometry'), dict) else geom
                coords = inner.get('coordinates') if isinstance(inner, dict) else None
                if coords and coords[0]:
                    first_ring = coords[0]
                    break
            if first_ring and detect_coordinate_system(first_ring) == 'utm':
                if not gis_config:
                    gis_config = {
                        'crs': 'EPSG:32737',
                        'zone': 37,
                        'southern': True,
                    }
                    development.gis_config = gis_config
                elif not gis_config.get('crs'):
                    gis_config = {**gis_config, 'crs': 'EPSG:32737', 'zone': 37, 'southern': True}
                    development.gis_config = gis_config

        for feature in features:
            keys = GisImportService._extract_lot_keys(feature)
            lot = await GisImportService._resolve_lot(db, development_id=development_id, keys=keys)
            label = keys.get('code') or keys.get('lot_number') or keys.get('lot_id') or '?'
            if not lot:
                not_found.append(str(label))
                continue

            stored = dict(feature['geometry'])
            if isinstance(stored.get('geometry'), dict):
                payload = {
                    'geometry': stored['geometry'],
                    'centroid': stored.get('centroid'),
                    'bounds': stored.get('bounds'),
                }
            else:
                payload = stored
            lot.coordinates = enrich_coordinates_with_wgs84(payload, gis_config)
            updated += 1
            matched_ids.append(str(lot.id))

        development_map = await DevelopmentMapService.ensure_for_development(db, development_id)
        await DevelopmentMapService.mark_geometry_import(db, development_map)

        return {
            'updated': updated,
            'not_found': not_found,
            'matched_lot_ids': matched_ids,
            'total_features': len(features),
            'development_map_id': str(development_map.id),
        }
