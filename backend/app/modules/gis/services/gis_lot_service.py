from uuid import UUID

from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.real_estate import Client, Development, Lot
from app.models.workflow import WorkflowInstance
from app.modules.gis.constants import GIS_LAYER_TYPES, GIS_STATUS_LABELS, GIS_STATUS_THEME
from app.modules.gis.schemas.gis import (
    GisLayerState,
    GisLotObject,
    GisMapBounds,
    GisMapResponse,
    GisPolygon,
    GisSearchRequest,
    GisSearchResponse,
    GisStatusThemeItem,
)
from app.modules.gis.services.geometry import parse_stored_coordinates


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
    ) -> GisLotObject:
        geom = parse_stored_coordinates(lot.coordinates)
        polygon = None
        centroid = None
        if geom:
            coords = geom['geometry']['coordinates']
            polygon = GisPolygon(coordinates=coords)
            centroid = geom.get('centroid')

        return GisLotObject(
            id=lot.id,
            code=lot.registry_number,
            lot_number=lot.lot_number,
            block=lot.block,
            polygon=polygon,
            centroid=centroid,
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
        with_geom = 0

        for lot in lots:
            wf = workflows_by_lot.get(lot.id)
            client_name = None
            if wf and wf.client_id and wf.client_id in clients:
                client_name = clients[wf.client_id].full_name
            obj = GisLotService._lot_to_gis(lot, client_name=client_name, workflow=wf)
            gis_lots.append(obj)
            if obj.has_geometry and obj.polygon:
                ring = obj.polygon.coordinates[0]
                xs = [p[0] for p in ring]
                ys = [p[1] for p in ring]
                bounds_acc.append({
                    'minX': min(xs), 'minY': min(ys), 'maxX': max(xs), 'maxY': max(ys),
                })
                with_geom += 1

        bounds = None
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

        return GisMapResponse(
            development_id=development.id,
            development_name=development.name,
            development_code=development.code,
            lots=gis_lots,
            bounds=bounds,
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

        if payload.client:
            term = f'%{payload.client.strip()}%'
            query = (
                query.outerjoin(WorkflowInstance, WorkflowInstance.lot_id == Lot.id)
                .outerjoin(Client, Client.id == WorkflowInstance.client_id)
                .where(
                    or_(
                        Client.full_name.ilike(term),
                        Client.client_number.ilike(term),
                    )
                )
            )

        result = await db.execute(query.order_by(Lot.block, Lot.lot_number))
        lots = list(result.scalars().unique().all())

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
            GisLotService._lot_to_gis(lot, workflow=wf_map.get(lot.id))
            for lot in lots
        ]
        return GisSearchResponse(items=items, total=len(items))


def lot_contract_client_id(workflow: WorkflowInstance | None, lot: Lot) -> UUID | None:
    if workflow and workflow.client_id:
        return workflow.client_id
    return None
