from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status
from fastapi.responses import Response
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import require_permission
from app.core.database import get_db
from app.core.permissions import PermissionCode
from app.modules.data_import.client_constants import CLIENT_IMPORT_FIELD_LABELS, ClientImportField
from app.modules.data_import.schemas.client_import import (
    ClientColumnMapping,
    ImportClientsRequest,
    ImportClientsResponse,
    ParseClientsResponse,
    ValidateClientsRequest,
    ValidateClientsResponse,
)
from app.modules.data_import.services.client_column_mapper import auto_map_client_columns
from app.modules.data_import.services.client_excel_io import build_client_template_xlsx
from app.modules.data_import.services.client_import_executor import ClientImportExecutor
from app.modules.data_import.services.client_import_validator import ClientImportValidator
from app.modules.data_import.services.excel_io import parse_xlsx

router = APIRouter(prefix='/data-import/clients', tags=['Data Import — Clientes'])

MAX_FILE_SIZE = 10 * 1024 * 1024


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
async def download_client_template(
    _auth=Depends(require_permission(PermissionCode.DATA_IMPORT_VIEW)),
):
    content = build_client_template_xlsx()
    return Response(
        content=content,
        media_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
        headers={'Content-Disposition': 'attachment; filename=modelo-importacao-clientes.xlsx'},
    )


@router.get('/fields')
async def list_client_import_fields(
    _auth=Depends(require_permission(PermissionCode.DATA_IMPORT_VIEW)),
):
    return {
        'fields': [
            {'key': field, 'label': CLIENT_IMPORT_FIELD_LABELS[field]}
            for field in ClientImportField
        ]
    }


@router.post('/parse', response_model=ParseClientsResponse)
async def parse_clients_file(
    file: UploadFile = File(...),
    _auth=Depends(require_permission(PermissionCode.DATA_IMPORT_VIEW)),
):
    content = await _read_upload(file)
    try:
        headers, rows = parse_xlsx(content)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    mapping = auto_map_client_columns(headers)
    return ParseClientsResponse(
        headers=headers,
        suggested_mapping=ClientColumnMapping(**mapping),
        total_rows=len(rows),
        rows=rows,
    )


@router.post('/validate', response_model=ValidateClientsResponse)
async def validate_clients(
    payload: ValidateClientsRequest,
    _auth=Depends(require_permission(PermissionCode.DATA_IMPORT_VIEW)),
    db: AsyncSession = Depends(get_db),
):
    return await ClientImportValidator.validate(
        db,
        column_mapping=payload.column_mapping.to_dict(),
        raw_rows=payload.rows,
    )


@router.post('/import', response_model=ImportClientsResponse)
async def import_clients(
    payload: ImportClientsRequest,
    auth=Depends(require_permission(PermissionCode.DATA_IMPORT_EXECUTE)),
    db: AsyncSession = Depends(get_db),
):
    try:
        return await ClientImportExecutor.execute(
            db,
            column_mapping=payload.column_mapping.to_dict(),
            raw_rows=payload.rows,
            user_id=auth.user.id,
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)) from exc
