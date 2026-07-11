"""Testes de importação GIS e associação polígono ↔ lote."""

from decimal import Decimal
from uuid import UUID, uuid4

import pytest

from app.core.database import AsyncSessionLocal
from app.models.development_map import DevelopmentMap
from app.models.real_estate import Development, Lot
from app.modules.gis.services.gis_import_service import GisImportService


@pytest.mark.asyncio
async def test_geojson_import_matches_by_lot_id():
    async with AsyncSessionLocal() as db:
        development = Development(
            code=f'T-{uuid4().hex[:6]}',
            name='Test GIS',
            country='Moçambique',
        )
        db.add(development)
        await db.flush()

        lot = Lot(
            development_id=development.id,
            lot_number='101',
            block='Q1',
            lot_type='residential',
            area=Decimal('1200'),
            price=Decimal('1000000'),
            status='available',
            registry_number='VC-Q1-101',
        )
        db.add(lot)
        await db.flush()

        report = await GisImportService.import_geojson(
            db,
            development_id=development.id,
            feature_collection={
                'type': 'FeatureCollection',
                'features': [
                    {
                        'type': 'Feature',
                        'properties': {'lot_id': str(lot.id)},
                        'geometry': {
                            'type': 'Polygon',
                            'coordinates': [[[0, 0], [30, 0], [30, 40], [0, 40], [0, 0]]],
                        },
                    }
                ],
            },
        )

        assert report['updated'] == 1
        assert str(lot.id) in report['matched_lot_ids']
        await db.refresh(lot)
        assert lot.coordinates is not None
        assert lot.coordinates['geometry']['type'] == 'Polygon'

        map_record = await db.get(DevelopmentMap, UUID(report['development_map_id']))
        assert map_record is not None
        assert map_record.development_id == development.id

        await db.rollback()


def test_extract_lot_keys_prioritises_lot_id():
    keys = GisImportService._extract_lot_keys(
        {
            'properties': {
                'lot_id': 'abc-123',
                'code': 'VC-001',
                'lot_number': '1',
            }
        }
    )
    assert keys['lot_id'] == 'abc-123'
    assert keys['code'] == 'VC-001'
