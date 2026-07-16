from datetime import date
from uuid import UUID

from fastapi import APIRouter, Depends, File, Form, UploadFile
from fastapi.responses import FileResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import require_any_permission, require_permission
from app.core.database import get_db
from app.core.permissions import PermissionCode
from app.modules.documentation.schemas.documentation import (
    SaleDocumentationAttach,
    SaleDocumentationCreate,
    SaleDocumentationIssue,
    SaleDocumentationItemResponse,
    SaleDocumentationReissue,
    SaleDocumentationUpdate,
)
from app.modules.documentation.services.documentation_service import SaleDocumentationService
from app.modules.workflow.api.errors import workflow_http_error
from app.modules.workflow.domain.exceptions import WorkflowError

router = APIRouter(prefix='/documentation', tags=['Documentação Comercial'])


@router.get('/workflow/{workflow_id}', response_model=list[SaleDocumentationItemResponse])
async def list_workflow_documentation(
    workflow_id: UUID,
    _auth=Depends(require_permission(PermissionCode.DOCUMENTS_VIEW)),
    db: AsyncSession = Depends(get_db),
):
    return await SaleDocumentationService.list_for_workflow(db, workflow_id)


@router.post('/workflow/{workflow_id}', response_model=SaleDocumentationItemResponse, status_code=201)
async def create_workflow_documentation(
    workflow_id: UUID,
    payload: SaleDocumentationCreate,
    auth=Depends(require_permission(PermissionCode.DOCUMENTS_CREATE)),
    db: AsyncSession = Depends(get_db),
):
    try:
        return await SaleDocumentationService.create(db, workflow_id, payload, user_id=auth.user.id)
    except WorkflowError as exc:
        raise workflow_http_error(exc) from exc


@router.post('/workflow/{workflow_id}/register', response_model=SaleDocumentationItemResponse, status_code=201)
async def register_workflow_documentation(
    workflow_id: UUID,
    document_type: str = Form(...),
    reference_number: str | None = Form(None),
    issued_at: date = Form(...),
    notes: str | None = Form(None),
    file: UploadFile = File(...),
    auth=Depends(
        require_any_permission(
            PermissionCode.DOCUMENTS_CREATE,
            PermissionCode.DOCUMENTS_UPLOAD,
            PermissionCode.DOCUMENTS_ISSUE,
        )
    ),
    db: AsyncSession = Depends(get_db),
):
    try:
        content = await file.read()
        return await SaleDocumentationService.register(
            db,
            workflow_id,
            document_type=document_type,
            reference_number=reference_number or None,
            issued_at=issued_at,
            notes=notes or None,
            file_name=file.filename or 'documento.pdf',
            file_content=content,
            mime_type=file.content_type,
            user_id=auth.user.id,
        )
    except WorkflowError as exc:
        raise workflow_http_error(exc) from exc


@router.patch('/{item_id}', response_model=SaleDocumentationItemResponse)
async def update_documentation(
    item_id: UUID,
    payload: SaleDocumentationUpdate,
    auth=Depends(require_permission(PermissionCode.DOCUMENTS_EDIT)),
    db: AsyncSession = Depends(get_db),
):
    try:
        return await SaleDocumentationService.update(db, item_id, payload, user_id=auth.user.id)
    except WorkflowError as exc:
        raise workflow_http_error(exc) from exc


@router.post('/{item_id}/issue', response_model=SaleDocumentationItemResponse)
async def issue_documentation(
    item_id: UUID,
    payload: SaleDocumentationIssue,
    auth=Depends(require_permission(PermissionCode.DOCUMENTS_ISSUE)),
    db: AsyncSession = Depends(get_db),
):
    try:
        return await SaleDocumentationService.issue(db, item_id, payload, user_id=auth.user.id)
    except WorkflowError as exc:
        raise workflow_http_error(exc) from exc


@router.post('/{item_id}/reissue', response_model=SaleDocumentationItemResponse)
async def reissue_documentation(
    item_id: UUID,
    payload: SaleDocumentationReissue,
    auth=Depends(require_permission(PermissionCode.DOCUMENTS_ISSUE)),
    db: AsyncSession = Depends(get_db),
):
    try:
        return await SaleDocumentationService.reissue(db, item_id, payload, user_id=auth.user.id)
    except WorkflowError as exc:
        raise workflow_http_error(exc) from exc


@router.post('/{item_id}/attachments', response_model=SaleDocumentationItemResponse)
async def attach_documentation_file(
    item_id: UUID,
    payload: SaleDocumentationAttach,
    auth=Depends(require_permission(PermissionCode.DOCUMENTS_EDIT)),
    db: AsyncSession = Depends(get_db),
):
    try:
        return await SaleDocumentationService.attach(db, item_id, payload, user_id=auth.user.id)
    except WorkflowError as exc:
        raise workflow_http_error(exc) from exc


@router.get('/attachments/{attachment_id}/download')
async def download_documentation_attachment(
    attachment_id: UUID,
    _auth=Depends(require_permission(PermissionCode.DOCUMENTS_VIEW)),
    db: AsyncSession = Depends(get_db),
):
    try:
        path, filename, mime_type = await SaleDocumentationService.get_attachment_file(db, attachment_id)
    except WorkflowError as exc:
        raise workflow_http_error(exc) from exc
    return FileResponse(path, filename=filename, media_type=mime_type or 'application/octet-stream')
