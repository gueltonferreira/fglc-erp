"""API — Settlement obligations."""

from __future__ import annotations

from pathlib import Path
from uuid import UUID

from fastapi import APIRouter, Depends, File, Query, UploadFile
from fastapi.responses import FileResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import require_permission
from app.core.config import settings
from app.core.database import get_db
from app.core.permissions import PermissionCode
from app.modules.settlements.schemas.settlement import (
    DevelopmentSettlementSummary,
    SettlementAlert,
    SettlementPaymentCreate,
    SettlementPaymentResponse,
    SettlementReconciliation,
    SettlementResponse,
    SettlementAttachmentResponse,
)
from app.modules.settlements.services.settlement_service import SettlementService
from app.modules.workflow.api.errors import workflow_http_error
from app.modules.workflow.domain.exceptions import WorkflowError
from app.schemas.common import PaginatedResponse

router = APIRouter(prefix='/settlements', tags=['Liquidações'])


@router.get('/reconciliation', response_model=SettlementReconciliation)
async def get_reconciliation(
    auth=Depends(require_permission(PermissionCode.SETTLEMENTS_VIEW)),
    db: AsyncSession = Depends(get_db),
):
    await SettlementService.refresh_overdue_statuses(db)
    return await SettlementService.get_reconciliation(db)


@router.get('/alerts', response_model=list[SettlementAlert])
async def get_settlement_alerts(
    limit: int = Query(50, ge=1, le=200),
    auth=Depends(require_permission(PermissionCode.SETTLEMENTS_VIEW)),
    db: AsyncSession = Depends(get_db),
):
    await SettlementService.refresh_overdue_statuses(db)
    return await SettlementService.get_alerts(db, limit=limit)


@router.get('', response_model=PaginatedResponse[SettlementResponse])
async def list_settlements(
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=200),
    development_id: UUID | None = None,
    status: str | None = None,
    overdue_only: bool = False,
    search: str | None = None,
    auth=Depends(require_permission(PermissionCode.SETTLEMENTS_VIEW)),
    db: AsyncSession = Depends(get_db),
):
    await SettlementService.refresh_overdue_statuses(db)
    items, total = await SettlementService.list_settlements(
        db,
        skip=skip,
        limit=limit,
        development_id=development_id,
        status=status,
        overdue_only=overdue_only,
        search=search,
    )
    return PaginatedResponse(items=items, total=total, skip=skip, limit=limit)


@router.get('/development/{development_id}/summary', response_model=DevelopmentSettlementSummary)
async def get_development_settlement_summary(
    development_id: UUID,
    auth=Depends(require_permission(PermissionCode.SETTLEMENTS_VIEW)),
    db: AsyncSession = Depends(get_db),
):
    try:
        return await SettlementService.get_development_summary(db, development_id)
    except WorkflowError as exc:
        raise workflow_http_error(exc) from exc


@router.get('/by-workflow/{workflow_id}', response_model=SettlementResponse | None)
async def get_settlement_by_workflow(
    workflow_id: UUID,
    auth=Depends(require_permission(PermissionCode.SETTLEMENTS_VIEW)),
    db: AsyncSession = Depends(get_db),
):
    return await SettlementService.get_by_workflow(db, workflow_id)


@router.get('/{settlement_id}', response_model=SettlementResponse)
async def get_settlement(
    settlement_id: UUID,
    auth=Depends(require_permission(PermissionCode.SETTLEMENTS_VIEW)),
    db: AsyncSession = Depends(get_db),
):
    try:
        return await SettlementService.get_settlement(db, settlement_id)
    except WorkflowError as exc:
        raise workflow_http_error(exc) from exc


@router.get('/{settlement_id}/payments', response_model=list[SettlementPaymentResponse])
async def list_settlement_payments(
    settlement_id: UUID,
    auth=Depends(require_permission(PermissionCode.SETTLEMENTS_VIEW)),
    db: AsyncSession = Depends(get_db),
):
    try:
        return await SettlementService.list_payments(db, settlement_id)
    except WorkflowError as exc:
        raise workflow_http_error(exc) from exc


@router.post('/{settlement_id}/payments', response_model=SettlementPaymentResponse, status_code=201)
async def register_settlement_payment(
    settlement_id: UUID,
    payload: SettlementPaymentCreate,
    auth=Depends(require_permission(PermissionCode.SETTLEMENTS_PAYMENTS)),
    db: AsyncSession = Depends(get_db),
):
    try:
        result = await SettlementService.register_payment(
            db, settlement_id, payload, user_id=auth.user.id
        )
        await db.commit()
        return result
    except WorkflowError as exc:
        await db.rollback()
        raise workflow_http_error(exc) from exc


@router.post(
    '/payments/{payment_id}/attachments',
    response_model=SettlementAttachmentResponse,
    status_code=201,
)
async def upload_settlement_attachment(
    payment_id: UUID,
    file: UploadFile = File(...),
    auth=Depends(require_permission(PermissionCode.SETTLEMENTS_ATTACHMENTS)),
    db: AsyncSession = Depends(get_db),
):
    try:
        content = await file.read()
        result = await SettlementService.add_payment_attachment(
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
async def download_settlement_attachment(
    attachment_id: UUID,
    auth=Depends(require_permission(PermissionCode.SETTLEMENTS_ATTACHMENTS)),
    db: AsyncSession = Depends(get_db),
):
    try:
        attachment = await SettlementService.get_attachment(db, attachment_id)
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
