from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import require_permission
from app.core.audit_service import AuditService
from app.core.database import get_db
from app.core.permissions import PermissionCode
from app.models.real_estate import Lot
from app.modules.gis.constants import GIS_STATUS_LABELS, GIS_STATUS_THEME, SUPPORTED_GEOMETRY_FORMATS
from app.modules.gis.schemas.gis import (
    GisGeoJsonImportRequest,
    GisLotDossier,
    GisMapResponse,
    GisSearchRequest,
    GisSearchResponse,
)
from app.modules.gis.services.geometry import parse_geojson_feature_collection
from app.modules.gis.services.gis_dossier_service import GisDossierService
from app.modules.gis.services.gis_lot_service import GisLotService

router = APIRouter(prefix='/gis', tags=['GIS'])


@router.get('/theme')
async def get_gis_theme(
    _auth=Depends(require_permission(PermissionCode.MAP_VIEW)),
):
    return {
        'statuses': GIS_STATUS_LABELS,
        'theme': GIS_STATUS_THEME,
        'supported_formats': list(SUPPORTED_GEOMETRY_FORMATS),
    }


@router.get('/developments/{development_id}/map', response_model=GisMapResponse)
async def get_development_map(
    development_id: UUID,
    _auth=Depends(require_permission(PermissionCode.MAP_VIEW)),
    db: AsyncSession = Depends(get_db),
):
    try:
        return await GisLotService.get_map(db, development_id)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc


@router.post('/lots/search', response_model=GisSearchResponse)
async def search_gis_lots(
    payload: GisSearchRequest,
    _auth=Depends(require_permission(PermissionCode.MAP_VIEW)),
    db: AsyncSession = Depends(get_db),
):
    return await GisLotService.search(db, payload)


@router.get('/lots/{lot_id}/dossier', response_model=GisLotDossier)
async def get_lot_dossier(
    lot_id: UUID,
    _auth=Depends(require_permission(PermissionCode.MAP_VIEW)),
    db: AsyncSession = Depends(get_db),
):
    try:
        return await GisDossierService.get_dossier(db, lot_id)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc


@router.post('/developments/{development_id}/geometries/geojson')
async def import_geojson_geometries(
    development_id: UUID,
    payload: GisGeoJsonImportRequest,
    auth=Depends(require_permission(PermissionCode.LOTS_UPDATE)),
    db: AsyncSession = Depends(get_db),
):
    """Importa geometrias GeoJSON e associa a lotes por código (preparado para parcelamento real)."""
    features = parse_geojson_feature_collection(payload.feature_collection)
    updated = 0
    not_found: list[str] = []

    for feature in features:
        code = feature.get('code')
        if not code:
            continue
        result = await db.execute(
            select(Lot).where(
                Lot.development_id == development_id,
                Lot.registry_number == str(code),
                Lot.deleted_at.is_(None),
            )
        )
        lot = result.scalar_one_or_none()
        if not lot:
            not_found.append(str(code))
            continue
        lot.coordinates = feature['geometry']
        updated += 1

    await AuditService.log(
        db,
        user_id=auth.user.id,
        action='gis.import.geojson',
        entity_name='development',
        entity_id=development_id,
        new_values={'updated': updated, 'not_found': len(not_found)},
    )
    await db.flush()

    return {
        'updated': updated,
        'not_found': not_found,
        'total_features': len(features),
    }
