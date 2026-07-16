"""Sincroniza geometrias oficiais da Vila Cumbula — actualiza apenas, nunca cria lotes."""

from __future__ import annotations

import json
import logging
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.real_estate import Development, Lot
from app.modules.gis.services.geometry import enrich_coordinates_with_wgs84, parse_stored_coordinates
from app.clients.fglc.paths import REPO_ROOT
from app.clients.fglc.vila_cumbula.catalog import (
    DEVELOPMENT_NAME,
    LOTS_PER_BLOCK,
    catalog_keys,
    is_canonical_lot,
    load_catalog,
)

logger = logging.getLogger(__name__)

GEOREF_PATH = REPO_ROOT / 'data' / 'cartography' / 'vila-cumbula' / 'output' / 'vila-cumbula.georef.json'
def _load_georef() -> dict:
    if not GEOREF_PATH.exists():
        raise FileNotFoundError(f'Georreferência em falta: {GEOREF_PATH}')
    return json.loads(GEOREF_PATH.read_text(encoding='utf-8'))


def _px_to_utm(px: float, py: float, georef: dict) -> tuple[float, float]:
    e = georef['affine_pixel_to_utm']['easting']
    n = georef['affine_pixel_to_utm']['northing']
    easting = e['a'] * px + e['b'] * py + e['tx']
    northing = n['c'] * px + n['d'] * py + n['ty']
    return round(easting, 3), round(northing, 3)


def _bbox_to_ring(bbox_px: list[float], georef: dict) -> list[list[float]]:
    x0, y0, x1, y1 = bbox_px
    corners = [(x0, y0), (x1, y0), (x1, y1), (x0, y1), (x0, y0)]
    return [list(_px_to_utm(px, py, georef)) for px, py in corners]


def _build_catalog_entries(catalog: dict, georef: dict) -> list[dict]:
    from app.modules.gis.services.geometry import normalize_polygon

    entries: list[dict] = []
    for item in catalog['lots']:
        block_num = (item['lot'] - 1) // LOTS_PER_BLOCK + 1
        seq = (item['lot'] - 1) % LOTS_PER_BLOCK + 1
        block = item.get('block') or f'Q{block_num:02d}'
        lot_number = f'{seq:03d}'
        registry = f'VC-{block}-{lot_number}'
        ring = _bbox_to_ring(item['bbox_px'], georef)
        normalized = normalize_polygon(ring)
        entries.append(
            {
                'block': block,
                'lot_number': lot_number,
                'registry_number': registry,
                'width': Decimal(str(item.get('width_m', 0))),
                'length': Decimal(str(item.get('length_m', 0))),
                'area': Decimal(str(item.get('area_m2', 0))),
                'coordinates': {
                    'crs': georef.get('crs', 'EPSG:32737'),
                    'geometry': normalized['geometry'],
                    'centroid': normalized['centroid'],
                    'bounds': normalized['bounds'],
                    'catalog_lot': item['lot'],
                    'cell_id': item.get('cell_id'),
                    'source': 'vila-cumbula-planta-oficial.pdf',
                },
            }
        )
    return entries


async def sync_vila_cumbula_gis(db: AsyncSession, *, development_name: str = DEVELOPMENT_NAME) -> dict:
    """Actualiza geometrias e metadados dos 759 lotes oficiais existentes."""
    catalog = load_catalog()
    georef = _load_georef()
    catalog_entries = _build_catalog_entries(catalog, georef)
    catalog_key_set, catalog_registries = catalog_keys(catalog)

    development = (
        await db.execute(
            select(Development).where(
                Development.name.ilike(development_name),
                Development.deleted_at.is_(None),
            )
        )
    ).scalar_one_or_none()
    if not development:
        raise RuntimeError(f"Empreendimento '{development_name}' não encontrado")

    gis_config = dict(development.gis_config or {})
    gis_config.update(
        {
            'crs': georef.get('crs', 'EPSG:32737'),
            'zone': 37,
            'southern': True,
            'origin_utm': [
                georef['affine_pixel_to_utm']['easting']['tx'],
                georef['affine_pixel_to_utm']['northing']['ty'],
            ],
            'affine_pixel_to_utm': georef.get('affine_pixel_to_utm'),
            'source': 'vila-cumbula-planta-oficial.pdf',
        }
    )
    development.gis_config = gis_config

    lots = list(
        (
            await db.execute(
                select(Lot).where(Lot.development_id == development.id, Lot.deleted_at.is_(None))
            )
        ).scalars().all()
    )

    by_key: dict[tuple[str, str], Lot] = {}
    for lot in lots:
        if lot.block and lot.lot_number:
            by_key[(lot.block, lot.lot_number)] = lot

    updated = 0
    missing: list[str] = []

    for entry in catalog_entries:
        key = (entry['block'], entry['lot_number'])
        lot = by_key.get(key)
        if not lot or not is_canonical_lot(lot, catalog_key_set, catalog_registries):
            missing.append(entry['registry_number'])
            continue

        lot.registry_number = entry['registry_number']
        if entry['width'] > 0:
            lot.width = entry['width']
        if entry['length'] > 0:
            lot.length = entry['length']
        if entry['area'] > 0:
            lot.area = entry['area']
            if lot.price <= 0:
                lot.price = entry['area'] * Decimal('3500')
        lot.coordinates = enrich_coordinates_with_wgs84(entry['coordinates'], gis_config)
        updated += 1

    await db.flush()

    with_geom = sum(1 for lot in lots if parse_stored_coordinates(lot.coordinates))
    report = {
        'development_id': str(development.id),
        'catalog_lots': len(catalog_entries),
        'active_lots': len(lots),
        'updated': updated,
        'missing_official_lots': missing[:10],
        'missing_count': len(missing),
        'lots_with_geometry': with_geom,
    }
    if missing:
        raise RuntimeError(
            f'Lotes oficiais em falta na base de dados ({len(missing)}). '
            'Execute purge_vila_cumbula_legacy antes de sincronizar.'
        )
    logger.info('Vila Cumbula GIS sync: %s', report)
    return report


async def ensure_vila_cumbula_gis(db: AsyncSession) -> dict | None:
    from app.clients.fglc.vila_cumbula.purge import ensure_vila_cumbula_production

    purge = await ensure_vila_cumbula_production(db)
    if purge.get('purged'):
        await db.flush()

    catalog = load_catalog()
    expected = len(catalog['lots'])

    development = (
        await db.execute(
            select(Development).where(
                Development.name.ilike(DEVELOPMENT_NAME),
                Development.deleted_at.is_(None),
            )
        )
    ).scalar_one_or_none()
    if not development:
        return None

    lots = list(
        (
            await db.execute(
                select(Lot).where(Lot.development_id == development.id, Lot.deleted_at.is_(None))
            )
        ).scalars().all()
    )
    if len(lots) != expected:
        return purge

    with_geom = sum(1 for lot in lots if parse_stored_coordinates(lot.coordinates))
    if with_geom >= expected:
        return {**purge, 'skipped_gis': True, 'lots_with_geometry': with_geom}

    gis_report = await sync_vila_cumbula_gis(db)
    return {**purge, **gis_report}


def main() -> None:
    import asyncio

    from app.core.database import AsyncSessionLocal

    async def run() -> None:
        async with AsyncSessionLocal() as db:
            from app.clients.fglc.vila_cumbula.purge import purge_vila_cumbula_legacy

            await purge_vila_cumbula_legacy(db)
            report = await sync_vila_cumbula_gis(db)
            await db.commit()
            print(json.dumps(report, indent=2, default=str))

    asyncio.run(run())


if __name__ == '__main__':
    main()
