"""API — Development Financial Obligations."""

from __future__ import annotations

from uuid import UUID

from pathlib import Path

from fastapi import APIRouter, Depends, File, Query, UploadFile
from fastapi.responses import FileResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import require_permission
from app.core.config import settings
from app.core.database import get_db
from app.core.permissions import PermissionCode
from app.modules.development_obligations.schemas.obligation import (
    DevelopmentObligationDashboard,
    ObligationAttachmentResponse,
    ObligationCreate,
    ObligationPaymentCreate,
    ObligationPaymentResponse,
    ObligationResponse,
    ObligationUpdate,
)
from app.modules.development_obligations.services.obligation_service import (
    DevelopmentObligationService,
)
from app.modules.workflow.api.errors import workflow_http_error
from app.modules.workflow.domain.exceptions import WorkflowError
from app.schemas.common import PaginatedResponse

router = APIRouter(
    prefix='/development-obligations',
    tags=['Obrigações Financeiras do Empreendimento'],
)


@router.get('', response_model=PaginatedResponse[ObligationResponse])
async def list_obligations(
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=200),
    development_id: UUID | None = None,
    status: str | None = None,
    auth=Depends(require_permission(PermissionCode.DEVELOPMENT_OBLIGATIONS_VIEW)),
    db: AsyncSession = Depends(get_db),
):
    items, total = await DevelopmentObligationService.list_obligations(
        db, skip=skip, limit=limit, development_id=development_id, status=status
    )
    return PaginatedResponse(items=items, total=total, skip=skip, limit=limit)


@router.get('/dashboard/{development_id}', response_model=DevelopmentObligationDashboard)
async def get_development_obligations_dashboard(
    development_id: UUID,
    auth=Depends(require_permission(PermissionCode.DEVELOPMENT_OBLIGATIONS_VIEW)),
    db: AsyncSession = Depends(get_db),
):
    try:
        return await DevelopmentObligationService.get_development_dashboard(db, development_id)
    except WorkflowError as exc:
        raise workflow_http_error(exc) from exc


@router.get('/{obligation_id}', response_model=ObligationResponse)
async def get_obligation(
    obligation_id: UUID,
    auth=Depends(require_permission(PermissionCode.DEVELOPMENT_OBLIGATIONS_VIEW)),
    db: AsyncSession = Depends(get_db),
):
    try:
        return await DevelopmentObligationService.get_obligation(db, obligation_id)
    except WorkflowError as exc:
        raise workflow_http_error(exc) from exc


@router.post('', response_model=ObligationResponse, status_code=201)
async def create_obligation(
    payload: ObligationCreate,
    auth=Depends(require_permission(PermissionCode.DEVELOPMENT_OBLIGATIONS_CREATE)),
    db: AsyncSession = Depends(get_db),
):
    try:
        result = await DevelopmentObligationService.create_obligation(
            db, payload, user_id=auth.user.id
        )
        await db.commit()
        return result
    except WorkflowError as exc:
        await db.rollback()
        raise workflow_http_error(exc) from exc


@router.patch('/{obligation_id}', response_model=ObligationResponse)
async def update_obligation(
    obligation_id: UUID,
    payload: ObligationUpdate,
    auth=Depends(require_permission(PermissionCode.DEVELOPMENT_OBLIGATIONS_UPDATE)),
    db: AsyncSession = Depends(get_db),
):
    try:
        result = await DevelopmentObligationService.update_obligation(
            db, obligation_id, payload, user_id=auth.user.id
        )
        await db.commit()
        return result
    except WorkflowError as exc:
        await db.rollback()
        raise workflow_http_error(exc) from exc


@router.delete('/{obligation_id}', status_code=204)
async def delete_obligation(
    obligation_id: UUID,
    auth=Depends(require_permission(PermissionCode.DEVELOPMENT_OBLIGATIONS_DELETE)),
    db: AsyncSession = Depends(get_db),
):
    try:
        await DevelopmentObligationService.delete_obligation(
            db, obligation_id, user_id=auth.user.id
        )
        await db.commit()
    except WorkflowError as exc:
        await db.rollback()
        raise workflow_http_error(exc) from exc


@router.get('/{obligation_id}/payments', response_model=list[ObligationPaymentResponse])
async def list_obligation_payments(
    obligation_id: UUID,
    auth=Depends(require_permission(PermissionCode.DEVELOPMENT_OBLIGATIONS_VIEW)),
    db: AsyncSession = Depends(get_db),
):
    try:
        return await DevelopmentObligationService.list_payments(db, obligation_id)
    except WorkflowError as exc:
        raise workflow_http_error(exc) from exc


@router.post('/{obligation_id}/payments', response_model=ObligationPaymentResponse, status_code=201)
async def register_obligation_payment(
    obligation_id: UUID,
    payload: ObligationPaymentCreate,
    auth=Depends(require_permission(PermissionCode.DEVELOPMENT_OBLIGATIONS_PAYMENTS)),
    db: AsyncSession = Depends(get_db),
):
    try:
        result = await DevelopmentObligationService.register_payment(
            db, obligation_id, payload, user_id=auth.user.id
        )
        await db.commit()
        return result
    except WorkflowError as exc:
        await db.rollback()
        raise workflow_http_error(exc) from exc


@router.post(
    '/payments/{payment_id}/attachments',
    response_model=ObligationAttachmentResponse,
    status_code=201,
)
async def upload_payment_attachment(
    payment_id: UUID,
    file: UploadFile = File(...),
    auth=Depends(require_permission(PermissionCode.DEVELOPMENT_OBLIGATIONS_ATTACHMENTS)),
    db: AsyncSession = Depends(get_db),
):
    try:
        content = await file.read()
        result = await DevelopmentObligationService.add_payment_attachment(
            db,
            payment_id,
            file_name=file.filename or 'anexo.pdf',
            file_content=content,
            mime_type=file.content_type,
            user_id=auth.user.id,
        )
        await db.commit()
        return result
    except WorkflowError as exc:
        await db.rollback()
        raise workflow_http_error(exc) from exc


@router.get('/attachments/{attachment_id}/download')
async def download_payment_attachment(
    attachment_id: UUID,
    auth=Depends(require_permission(PermissionCode.DEVELOPMENT_OBLIGATIONS_ATTACHMENTS)),
    db: AsyncSession = Depends(get_db),
):
    try:
        attachment = await DevelopmentObligationService.get_attachment(db, attachment_id)
        full_path = Path(settings.upload_dir) / attachment.file_path
        if not full_path.is_file():
            raise WorkflowError('Ficheiro não encontrado no servidor')
        return FileResponse(
            path=full_path,
            filename=attachment.file_name,
            media_type=attachment.mime_type or 'application/octet-stream',
        )
    except WorkflowError as exc:
        raise workflow_http_error(exc) from exc
