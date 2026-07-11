from uuid import UUID

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status
from fastapi.responses import Response
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import require_permission
from app.core.database import get_db
from app.core.permissions import PermissionCode
from app.models.real_estate import Lot
from app.modules.data_import.constants import LOT_IMPORT_FIELD_LABELS, LotImportField
from app.modules.data_import.schemas.lot_import import (
    ColumnMapping,
    ImportLotsRequest,
    ImportLotsResponse,
    ParseLotsResponse,
    ValidateLotsRequest,
    ValidateLotsResponse,
)
from app.modules.data_import.services.column_mapper import auto_map_columns
from app.modules.data_import.services.excel_io import build_export_xlsx, build_template_xlsx, parse_xlsx
from app.modules.data_import.services.lot_import_executor import LotImportExecutor
from app.modules.data_import.services.lot_import_validator import LotImportValidator

router = APIRouter(prefix='/data-import/lots', tags=['Data Import — Lotes'])

MAX_FILE_SIZE = 10 * 1024 * 1024  # 10 MB


async def _read_upload(file: UploadFile) -> bytes:
    if not file.filename or not file.filename.lower().endswith('.xlsx'):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail='Apenas ficheiros .xlsx são aceites',
        )
    content = await file.read()
    if len(content) > MAX_FILE_SIZE:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail='Ficheiro excede o limite de 10 MB',
        )
    if len(content) == 0:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail='Ficheiro vazio')
    return content


@router.get('/template')
async def download_template(
    _auth=Depends(require_permission(PermissionCode.DATA_IMPORT_VIEW)),
):
    content = build_template_xlsx()
    return Response(
        content=content,
        media_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
        headers={'Content-Disposition': 'attachment; filename=modelo-importacao-lotes.xlsx'},
    )


@router.get('/export')
async def export_lots(
    development_id: UUID,
    _auth=Depends(require_permission(PermissionCode.DATA_IMPORT_VIEW)),
    db: AsyncSession = Depends(get_db),
):
    query = (
        select(Lot)
        .where(Lot.development_id == development_id, Lot.deleted_at.is_(None))
        .order_by(Lot.block, Lot.lot_number)
    )
    result = await db.execute(query)
    lots = result.scalars().all()

    STATUS_LABELS = {
        'available': 'Disponível',
        'reserved': 'Reservado',
        'sold': 'Vendido',
        'blocked': 'Bloqueado',
        'cancelled': 'Cancelado',
    }
    TYPE_LABELS = {
        'residential': 'Residencial',
        'commercial': 'Comercial',
        'mixed': 'Misto',
        'industrial': 'Industrial',
    }

    rows = [
        {
            'code': lot.registry_number,
            'block': lot.block,
            'lot_number': lot.lot_number,
            'lot_type': TYPE_LABELS.get(lot.lot_type, lot.lot_type),
            'width': float(lot.width) if lot.width is not None else None,
            'length': float(lot.length) if lot.length is not None else None,
            'area': float(lot.area),
            'price': float(lot.price),
            'status': STATUS_LABELS.get(lot.status, lot.status),
            'notes': lot.notes,
        }
        for lot in lots
    ]
    content = build_export_xlsx(rows)
    return Response(
        content=content,
        media_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
        headers={'Content-Disposition': 'attachment; filename=lotes-exportados.xlsx'},
    )


@router.get('/fields')
async def list_import_fields(
    _auth=Depends(require_permission(PermissionCode.DATA_IMPORT_VIEW)),
):
    return {
        'fields': [
            {'key': field, 'label': LOT_IMPORT_FIELD_LABELS[field]}
            for field in LotImportField
        ]
    }


@router.post('/parse', response_model=ParseLotsResponse)
async def parse_lots_file(
    file: UploadFile = File(...),
    _auth=Depends(require_permission(PermissionCode.DATA_IMPORT_VIEW)),
):
    content = await _read_upload(file)
    try:
        headers, rows = parse_xlsx(content)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    mapping = auto_map_columns(headers)
    return ParseLotsResponse(
        headers=headers,
        suggested_mapping=ColumnMapping(**mapping),
        total_rows=len(rows),
        rows=rows,
    )


@router.post('/validate', response_model=ValidateLotsResponse)
async def validate_lots(
    payload: ValidateLotsRequest,
    _auth=Depends(require_permission(PermissionCode.DATA_IMPORT_VIEW)),
    db: AsyncSession = Depends(get_db),
):
    try:
        return await LotImportValidator.validate(
            db,
            development_id=payload.development_id,
            column_mapping=payload.column_mapping.to_dict(),
            raw_rows=payload.rows,
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc


@router.post('/import', response_model=ImportLotsResponse)
async def import_lots(
    payload: ImportLotsRequest,
    auth=Depends(require_permission(PermissionCode.DATA_IMPORT_EXECUTE)),
    db: AsyncSession = Depends(get_db),
):
    try:
        return await LotImportExecutor.execute(
            db,
            development_id=payload.development_id,
            column_mapping=payload.column_mapping.to_dict(),
            raw_rows=payload.rows,
            user_id=auth.user.id,
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)) from exc
