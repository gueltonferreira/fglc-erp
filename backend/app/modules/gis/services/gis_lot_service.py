from uuid import UUID

import re

from sqlalchemy import and_, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.real_estate import Client, Contract, Development, Lot
from app.models.user import User
from app.models.workflow import WorkflowInstance
from app.modules.gis.constants import GIS_LAYER_TYPES, GIS_STATUS_LABELS, GIS_STATUS_THEME
from app.modules.gis.schemas.gis import (
    DevelopmentMapResponse,
    GisLayerState,
    GisLatLng,
    GisLatLngBounds,
    GisLotObject,
    GisMapBounds,
    GisMapResponse,
    GisPolygon,
    GisSearchRequest,
    GisSearchResponse,
    GisStatusThemeItem,
)
from app.modules.gis.services.geometry import parse_stored_coordinates, wgs84_geometry_from_stored
from app.modules.gis.services.development_map_service import DevelopmentMapService


class GisLotService:
    @staticmethod
    def _theme() -> list[GisStatusThemeItem]:
        return [
            GisStatusThemeItem(
                status=status,
                label=GIS_STATUS_LABELS[status],
                stroke=theme['stroke'],
                fill=theme['fill'],
                fillOpacity=theme['fillOpacity'],
            )
            for status, theme in GIS_STATUS_THEME.items()
        ]

    @staticmethod
    def _layers() -> list[GisLayerState]:
        labels = {
            'lots': 'Lotes',
            'blocks': 'Quadras',
            'labels': 'Etiquetas',
            'grid': 'Grelha',
        }
        return [GisLayerState(id=layer, label=labels[layer], visible=True) for layer in GIS_LAYER_TYPES]

    @staticmethod
    def _lot_to_gis(
        lot: Lot,
        *,
        client_name: str | None = None,
        workflow: WorkflowInstance | None = None,
        gis_config: dict | None = None,
    ) -> GisLotObject:
        geom = parse_stored_coordinates(lot.coordinates)
        polygon = None
        polygon_wgs84 = None
        centroid = None
        centroid_wgs84 = None
        if geom:
            coords = geom['geometry']['coordinates']
            polygon = GisPolygon(coordinates=coords)
            centroid = geom.get('centroid')
            wgs84 = wgs84_geometry_from_stored(lot.coordinates, gis_config)
            if wgs84:
                polygon_wgs84 = GisPolygon(coordinates=wgs84['geometry']['coordinates'])
                c = wgs84.get('centroid')
                if c and len(c) >= 2:
                    centroid_wgs84 = GisLatLng(lat=c[1], lng=c[0])

        return GisLotObject(
            id=lot.id,
            code=lot.registry_number,
            lot_number=lot.lot_number,
            block=lot.block,
            polygon=polygon,
            polygon_wgs84=polygon_wgs84,
            centroid=centroid,
            centroid_wgs84=centroid_wgs84,
            width=lot.width,
            length=lot.length,
            area=lot.area,
            status=lot.status,
            deal_id=workflow.id if workflow else None,
            client_id=lot_contract_client_id(workflow, lot),
            workflow_id=workflow.id if workflow else None,
            client_name=client_name,
            price=lot.price,
            has_geometry=polygon is not None,
        )

    @staticmethod
    async def get_map(db: AsyncSession, development_id: UUID) -> GisMapResponse:
        development = await db.get(Development, development_id)
        if not development or development.deleted_at is not None:
            raise ValueError('Empreendimento não encontrado')

        lots_query = (
            select(Lot)
            .where(Lot.development_id == development_id, Lot.deleted_at.is_(None))
            .order_by(Lot.block, Lot.lot_number)
        )
        lots_result = await db.execute(lots_query)
        lots = list(lots_result.scalars().all())

        wf_query = select(WorkflowInstance).where(
            WorkflowInstance.development_id == development_id,
            WorkflowInstance.deleted_at.is_(None),
            WorkflowInstance.lot_id.isnot(None),
        )
        wf_result = await db.execute(wf_query)
        workflows_by_lot = {w.lot_id: w for w in wf_result.scalars().all() if w.lot_id}

        client_ids = {w.client_id for w in workflows_by_lot.values() if w.client_id}
        clients: dict[UUID, Client] = {}
        if client_ids:
            cr = await db.execute(select(Client).where(Client.id.in_(client_ids)))
            clients = {c.id: c for c in cr.scalars().all()}

        gis_lots: list[GisLotObject] = []
        bounds_acc: list[dict[str, float]] = []
        bounds_wgs84_acc: list[dict[str, float]] = []
        with_geom = 0

        for lot in lots:
            wf = workflows_by_lot.get(lot.id)
            client_name = None
            if wf and wf.client_id and wf.client_id in clients:
                client_name = clients[wf.client_id].full_name
            obj = GisLotService._lot_to_gis(
                lot,
                client_name=client_name,
                workflow=wf,
                gis_config=development.gis_config,
            )
            gis_lots.append(obj)
            if obj.has_geometry and obj.polygon:
                ring = obj.polygon.coordinates[0]
                xs = [p[0] for p in ring]
                ys = [p[1] for p in ring]
                bounds_acc.append({
                    'minX': min(xs), 'minY': min(ys), 'maxX': max(xs), 'maxY': max(ys),
                })
                with_geom += 1
            if obj.polygon_wgs84:
                ring = obj.polygon_wgs84.coordinates[0]
                bounds_wgs84_acc.append({
                    'south': min(p[1] for p in ring),
                    'north': max(p[1] for p in ring),
                    'west': min(p[0] for p in ring),
                    'east': max(p[0] for p in ring),
                })

        bounds = None
        bounds_wgs84 = None
        map_center = None
        if bounds_acc:
            bounds = GisMapBounds(
                min_x=min(b['minX'] for b in bounds_acc),
                min_y=min(b['minY'] for b in bounds_acc),
                max_x=max(b['maxX'] for b in bounds_acc),
                max_y=max(b['maxY'] for b in bounds_acc),
            )
        elif development.gis_config and development.gis_config.get('bounds'):
            b = development.gis_config['bounds']
            bounds = GisMapBounds(
                min_x=float(b['minX']),
                min_y=float(b['minY']),
                max_x=float(b['maxX']),
                max_y=float(b['maxY']),
            )

        if bounds_wgs84_acc:
            bounds_wgs84 = GisLatLngBounds(
                south=min(b['south'] for b in bounds_wgs84_acc),
                north=max(b['north'] for b in bounds_wgs84_acc),
                west=min(b['west'] for b in bounds_wgs84_acc),
                east=max(b['east'] for b in bounds_wgs84_acc),
            )
            map_center = GisLatLng(
                lat=(bounds_wgs84.south + bounds_wgs84.north) / 2,
                lng=(bounds_wgs84.west + bounds_wgs84.east) / 2,
            )
        elif development.gis_config:
            anchor = development.gis_config.get('anchor')
            if isinstance(anchor, dict):
                lat = anchor.get('lat') or anchor.get('latitude')
                lng = anchor.get('lng') or anchor.get('lon') or anchor.get('longitude')
                if lat is not None and lng is not None:
                    map_center = GisLatLng(lat=float(lat), lng=float(lng))

        development_map = await DevelopmentMapService.get_for_development(db, development_id)
        map_response = None
        if development_map:
            map_response = DevelopmentMapResponse.model_validate(development_map)

        return GisMapResponse(
            development_id=development.id,
            development_name=development.name,
            development_code=development.code,
            development_map=map_response,
            lots=gis_lots,
            bounds=bounds,
            bounds_wgs84=bounds_wgs84,
            map_center=map_center,
            theme=GisLotService._theme(),
            layers=GisLotService._layers(),
            lots_with_geometry=with_geom,
            lots_total=len(gis_lots),
        )

    @staticmethod
    async def search(db: AsyncSession, payload: GisSearchRequest) -> GisSearchResponse:
        query = (
            select(Lot)
            .where(Lot.development_id == payload.development_id, Lot.deleted_at.is_(None))
        )

        if payload.code:
            term = f'%{payload.code.strip()}%'
            query = query.where(
                Lot.registry_number.ilike(term) | Lot.lot_number.ilike(term)
            )
        if payload.block:
            query = query.where(Lot.block.ilike(f'%{payload.block.strip()}%'))
        if payload.status:
            query = query.where(Lot.status == payload.status)

        if payload.dimension:
            raw = payload.dimension.strip().lower().replace(' ', '').replace('×', 'x')
            match = re.match(r'^(\d+(?:\.\d+)?)x(\d+(?:\.\d+)?)$', raw)
            if match:
                w, length = float(match.group(1)), float(match.group(2))
                query = query.where(
                    or_(
                        and_(Lot.width == w, Lot.length == length),
                        and_(Lot.width == length, Lot.length == w),
                    )
                )

        if payload.client or payload.phone or payload.owner:
            term_client = f'%{payload.client.strip()}%' if payload.client else None
            term_owner = f'%{payload.owner.strip()}%' if payload.owner else None
            term_phone = f'%{payload.phone.strip()}%' if payload.phone else None
            query = query.outerjoin(
                WorkflowInstance,
                and_(
                    WorkflowInstance.lot_id == Lot.id,
                    WorkflowInstance.deleted_at.is_(None),
                ),
            ).outerjoin(Client, Client.id == WorkflowInstance.client_id)
            if term_owner:
                query = query.outerjoin(User, User.id == WorkflowInstance.owner_id)
            client_filters = []
            if term_client:
                client_filters.append(
                    or_(
                        Client.full_name.ilike(term_client),
                        Client.client_number.ilike(term_client),
                    )
                )
            if term_owner:
                client_filters.append(User.full_name.ilike(term_owner))
            if term_phone:
                client_filters.append(
                    or_(
                        Client.phone.ilike(term_phone),
                        Client.alternate_phone.ilike(term_phone),
                    )
                )
            if client_filters:
                query = query.where(or_(*client_filters) if len(client_filters) > 1 else client_filters[0])

        if payload.contract:
            term = f'%{payload.contract.strip()}%'
            query = query.join(
                Contract,
                and_(Contract.lot_id == Lot.id, Contract.deleted_at.is_(None)),
            ).where(Contract.contract_number.ilike(term))

        result = await db.execute(query.order_by(Lot.block, Lot.lot_number))
        lots = list(result.scalars().unique().all())

        development = await db.get(Development, payload.development_id)
        gis_config = development.gis_config if development else None

        wf_map: dict[UUID, WorkflowInstance] = {}
        if lots:
            wf_r = await db.execute(
                select(WorkflowInstance).where(
                    WorkflowInstance.lot_id.in_([lot.id for lot in lots]),
                    WorkflowInstance.deleted_at.is_(None),
                )
            )
            wf_map = {w.lot_id: w for w in wf_r.scalars().all() if w.lot_id}

        items = [
            GisLotService._lot_to_gis(
                lot,
                workflow=wf_map.get(lot.id),
                gis_config=gis_config,
            )
            for lot in lots
        ]
        return GisSearchResponse(items=items, total=len(items))


def lot_contract_client_id(workflow: WorkflowInstance | None, lot: Lot) -> UUID | None:
    if workflow and workflow.client_id:
        return workflow.client_id
    return None
