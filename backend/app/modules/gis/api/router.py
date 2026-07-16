from uuid import UUID

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import require_permission
from app.core.audit_service import AuditService
from app.core.config import settings
from app.core.database import get_db
from app.core.permissions import PermissionCode
from app.modules.gis.constants import GIS_STATUS_LABELS, GIS_STATUS_THEME, SUPPORTED_GEOMETRY_FORMATS
from app.modules.gis.schemas.gis import (
    DevelopmentMapResponse,
    GisGeoJsonImportRequest,
    GisLotDossier,
    GisMapResponse,
    GisSearchRequest,
    GisSearchResponse,
)
from app.modules.gis.services.development_map_service import DevelopmentMapService
from app.modules.gis.services.gis_dossier_service import GisDossierService
from app.modules.gis.services.gis_import_service import GisImportService
from app.modules.gis.services.gis_lot_service import GisLotService

router = APIRouter(prefix='/gis', tags=['GIS'])


@router.get('/theme')
async def get_gis_theme(
    _auth=Depends(require_permission(PermissionCode.MAP_VIEW)),
    db: AsyncSession = Depends(get_db),
):
    from app.modules.company.services.company_settings_service import CompanySettingsService

    maps = {}
    try:
        company = await CompanySettingsService.get_or_create(db)
        maps = company.google_maps_config or {}
    except Exception:
        maps = {}

    api_key = (maps.get('api_key') or settings.google_maps_api_key or '').strip() or None
    map_id = (maps.get('map_id') or settings.google_maps_map_id or '').strip() or None
    return {
        'statuses': GIS_STATUS_LABELS,
        'theme': GIS_STATUS_THEME,
        'supported_formats': list(SUPPORTED_GEOMETRY_FORMATS),
        'google_maps_api_key': api_key,
        'google_maps_map_id': map_id,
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


@router.get('/developments/{development_id}/development-map', response_model=DevelopmentMapResponse)
async def get_development_map_record(
    development_id: UUID,
    _auth=Depends(require_permission(PermissionCode.MAP_VIEW)),
    db: AsyncSession = Depends(get_db),
):
    record = await DevelopmentMapService.get_for_development(db, development_id)
    if not record:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail='Mapa do empreendimento não configurado')
    return DevelopmentMapResponse.model_validate(record)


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
    """Importa geometrias GeoJSON e associa cada polígono a um lote (lot.id prioritário)."""
    report = await GisImportService.import_geojson(
        db,
        development_id=development_id,
        feature_collection=payload.feature_collection,
    )

    await AuditService.log(
        db,
        user_id=auth.user.id,
        action='gis.import.geojson',
        entity_name='development',
        entity_id=development_id,
        new_values=report,
    )
    await db.flush()
    return report


@router.post('/developments/{development_id}/reference-map')
async def upload_reference_map_pdf(
    development_id: UUID,
    file: UploadFile = File(...),
    auth=Depends(require_permission(PermissionCode.LOTS_UPDATE)),
    db: AsyncSession = Depends(get_db),
):
    """Regista o PDF oficial do empreendimento (referência visual; polígonos via GeoJSON)."""
    if not file.filename or not file.filename.lower().endswith('.pdf'):
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail='Apenas ficheiros PDF')

    content = await file.read()
    if not content:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail='Ficheiro vazio')

    from pathlib import Path

    dest_dir = Path(settings.upload_dir) / 'development-maps' / str(development_id)
    dest_dir.mkdir(parents=True, exist_ok=True)
    dest_path = dest_dir / file.filename
    dest_path.write_bytes(content)

    record = await DevelopmentMapService.register_reference_pdf(
        db,
        development_id,
        file_path=str(dest_path.relative_to(settings.upload_dir)),
        notes=f'PDF oficial carregado: {file.filename}',
    )

    await AuditService.log(
        db,
        user_id=auth.user.id,
        action='gis.upload.reference_pdf',
        entity_name='development_map',
        entity_id=record.id,
        new_values={'file': file.filename},
    )
    await db.flush()

    return DevelopmentMapResponse.model_validate(record)
