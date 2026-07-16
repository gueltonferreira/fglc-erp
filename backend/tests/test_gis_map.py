"""Testes do serviço GIS — mapa, pesquisa e dossiê."""

from datetime import date
from decimal import Decimal
from uuid import uuid4

import pytest

from app.core.database import AsyncSessionLocal
from app.models.crm import Lead
from app.models.real_estate import Client, Contract, Development, Lot, Reservation
from app.modules.gis.schemas.gis import GisSearchRequest
from app.modules.gis.services.gis_dossier_service import GisDossierService
from app.modules.gis.services.gis_lot_service import GisLotService
from app.modules.gis.services.geometry import utm_to_wgs84


@pytest.mark.asyncio
async def test_search_by_dimension():
    async with AsyncSessionLocal() as db:
        development = Development(
            code=f'T-{uuid4().hex[:6]}',
            name='GIS Dim Search',
            country='Moçambique',
        )
        db.add(development)
        await db.flush()

        lot_a = Lot(
            development_id=development.id,
            lot_number='001',
            block='Q01',
            lot_type='residential',
            width=Decimal('30'),
            length=Decimal('40'),
            area=Decimal('1200'),
            price=Decimal('1000000'),
            status='available',
            registry_number='VC-Q01-001',
        )
        lot_b = Lot(
            development_id=development.id,
            lot_number='002',
            block='Q01',
            lot_type='residential',
            width=Decimal('20'),
            length=Decimal('30'),
            area=Decimal('600'),
            price=Decimal('500000'),
            status='available',
            registry_number='VC-Q01-002',
        )
        db.add_all([lot_a, lot_b])
        await db.flush()

        result = await GisLotService.search(
            db,
            GisSearchRequest(development_id=development.id, dimension='30x40'),
        )
        assert result.total == 1
        assert result.items[0].id == lot_a.id

        await db.rollback()


@pytest.mark.asyncio
async def test_search_by_phone_and_contract():
    async with AsyncSessionLocal() as db:
        development = Development(
            code=f'T-{uuid4().hex[:6]}',
            name='GIS Phone Contract',
            country='Moçambique',
        )
        db.add(development)
        await db.flush()

        client = Client(
            client_number=f'C-{uuid4().hex[:6]}',
            full_name='Maria Silva',
            phone='+258841234567',
        )
        db.add(client)
        await db.flush()

        lot = Lot(
            development_id=development.id,
            lot_number='010',
            block='Q02',
            lot_type='residential',
            area=Decimal('1200'),
            price=Decimal('1000000'),
            status='in_payment',
            registry_number='VC-Q02-010',
        )
        db.add(lot)
        await db.flush()

        contract = Contract(
            contract_number='CTR-2026-010',
            client_id=client.id,
            lot_id=lot.id,
            total_amount=Decimal('1000000'),
            status='active',
            contract_date=date(2026, 1, 1),
        )
        db.add(contract)
        await db.flush()

        from app.models.workflow import WorkflowInstance

        wf = WorkflowInstance(
            reference_number=f'WF-{uuid4().hex[:6]}',
            workflow_type='sale_lot',
            current_state='IN_PAYMENT',
            version=1,
            subject_type='lot',
            subject_id=lot.id,
            lot_id=lot.id,
            client_id=client.id,
            development_id=development.id,
        )
        db.add(wf)
        await db.flush()

        by_phone = await GisLotService.search(
            db,
            GisSearchRequest(development_id=development.id, phone='841234567'),
        )
        assert by_phone.total == 1
        assert by_phone.items[0].id == lot.id

        by_contract = await GisLotService.search(
            db,
            GisSearchRequest(development_id=development.id, contract='CTR-2026'),
        )
        assert by_contract.total == 1
        assert by_contract.items[0].id == lot.id

        await db.rollback()


@pytest.mark.asyncio
async def test_dossier_includes_price_and_development():
    async with AsyncSessionLocal() as db:
        development = Development(
            code=f'T-{uuid4().hex[:6]}',
            name='Vila Test',
            country='Moçambique',
            city='Maputo',
        )
        db.add(development)
        await db.flush()

        lot = Lot(
            development_id=development.id,
            lot_number='101',
            block='Q1',
            lot_type='residential',
            area=Decimal('1200'),
            width=Decimal('30'),
            length=Decimal('40'),
            price=Decimal('2500000'),
            status='available',
            registry_number='VC-Q1-101',
            coordinates={
                'crs': 'EPSG:32737',
                'geometry': {
                    'type': 'Polygon',
                    'coordinates': [[[455500, 7116500], [455530, 7116500], [455530, 7116540], [455500, 7116540], [455500, 7116500]]],
                },
                'centroid': [455515, 7116520],
            },
        )
        db.add(lot)
        await db.flush()

        dossier = await GisDossierService.get_dossier(db, lot.id)
        assert dossier.price == Decimal('2500000')
        assert dossier.development_name == 'Vila Test'
        assert dossier.development_id == development.id
        assert dossier.location is not None
        assert dossier.location.utm_easting == 455515
        assert dossier.location.latitude is not None
        assert dossier.location.longitude is not None

        await db.rollback()


@pytest.mark.asyncio
async def test_dossier_includes_lead_reservation_and_balance():
    async with AsyncSessionLocal() as db:
        development = Development(code=f'T-{uuid4().hex[:6]}', name='Full Dossier', country='Moçambique')
        db.add(development)
        await db.flush()

        client = Client(client_number=f'C-{uuid4().hex[:6]}', full_name='João Costa')
        lead = Lead(
            lead_number=f'L-{uuid4().hex[:6]}',
            full_name='Lead Original',
            phone='+258849999999',
            origin='walk_in',
            status='converted',
        )
        db.add_all([client, lead])
        await db.flush()

        lot = Lot(
            development_id=development.id,
            lot_number='050',
            block='Q5',
            lot_type='residential',
            area=Decimal('1200'),
            price=Decimal('500000'),
            status='reserved',
            registry_number='VC-Q5-050',
        )
        db.add(lot)
        await db.flush()

        reservation = Reservation(
            reservation_number=f'R-{uuid4().hex[:6]}',
            client_id=client.id,
            lot_id=lot.id,
            lead_id=lead.id,
            status='active',
        )
        db.add(reservation)
        await db.flush()

        contract = Contract(
            contract_number='CTR-BAL-001',
            client_id=client.id,
            lot_id=lot.id,
            total_amount=Decimal('500000'),
            status='active',
            contract_date=date(2026, 1, 1),
        )
        db.add(contract)
        await db.flush()

        from app.models.real_estate import Payment

        db.add(
            Payment(
                contract_id=contract.id,
                payment_number=f'PG-{uuid4().hex[:6]}',
                installment_number=1,
                amount_due=Decimal('250000'),
                original_amount=Decimal('250000'),
                current_balance=Decimal('150000'),
                amount_paid=Decimal('100000'),
                status='partial',
                due_date=date(2026, 2, 1),
            )
        )
        await db.flush()

        dossier = await GisDossierService.get_dossier(db, lot.id)
        assert dossier.lead is not None
        assert dossier.lead.full_name == 'Lead Original'
        assert dossier.reservation is not None
        assert dossier.balance is not None
        assert dossier.balance.outstanding == Decimal('150000')

        await db.rollback()


@pytest.mark.asyncio
async def test_map_includes_wgs84_bounds():
    async with AsyncSessionLocal() as db:
        development = Development(
            code=f'T-{uuid4().hex[:6]}',
            name='GIS WGS84 Map',
            country='Moçambique',
            gis_config={'crs': 'EPSG:32737'},
        )
        db.add(development)
        await db.flush()

        lot = Lot(
            development_id=development.id,
            lot_number='001',
            block='Q01',
            lot_type='residential',
            area=Decimal('1200'),
            price=Decimal('1000000'),
            status='available',
            registry_number='VC-Q01-001',
            coordinates={
                'geometry': {
                    'type': 'Polygon',
                    'coordinates': [
                        [
                            [455500, 7116500],
                            [455530, 7116500],
                            [455530, 7116540],
                            [455500, 7116540],
                            [455500, 7116500],
                        ]
                    ],
                },
                'centroid': [455515, 7116520],
            },
        )
        db.add(lot)
        await db.flush()

        map_data = await GisLotService.get_map(db, development.id)
        assert map_data.bounds_wgs84 is not None
        assert map_data.map_center is not None
        assert len(map_data.lots) == 1
        assert map_data.lots[0].polygon_wgs84 is not None
        assert map_data.lots[0].centroid_wgs84 is not None

        await db.rollback()


def test_utm_to_wgs84_conversion():
    lat, lon = utm_to_wgs84(455515.0, 7116520.0)
    assert -90 <= lat <= 90
    assert -180 <= lon <= 180


def test_ring_to_wgs84_from_utm():
    from app.modules.gis.services.geometry import ring_to_wgs84

    ring = [
        [455500, 7116500],
        [455530, 7116500],
        [455530, 7116540],
        [455500, 7116540],
        [455500, 7116500],
    ]
    wgs84 = ring_to_wgs84(ring, {'crs': 'EPSG:32737'})
    assert len(wgs84) == 5
    assert all(-180 <= p[0] <= 180 and -90 <= p[1] <= 90 for p in wgs84)


def test_ring_to_wgs84_from_planar_with_origin():
    from app.modules.gis.services.geometry import ring_to_wgs84

    ring = [[0, 0], [30, 0], [30, 40], [0, 40], [0, 0]]
    gis_config = {
        'crs': 'EPSG:32737',
        'origin_utm': [455335.496, 7116713.946],
    }
    wgs84 = ring_to_wgs84(ring, gis_config)
    assert len(wgs84) == 5
    assert all(-180 <= p[0] <= 180 and -90 <= p[1] <= 90 for p in wgs84)
