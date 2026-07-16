"""API REST — Finance Tasks (Sales → Cashier handoff)."""

from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import require_permission
from app.core.database import get_db
from app.core.permissions import PermissionCode
from app.modules.finance_tasks.schemas import (
    FinanceTaskConfirmRequest,
    FinanceTaskConfirmResult,
    FinanceTaskCreateHandoff,
    FinanceTaskResponse,
)
from app.modules.finance_tasks.services import FinanceTaskService
from app.modules.workflow.api.errors import workflow_http_error
from app.modules.workflow.domain.exceptions import WorkflowError
from app.schemas.common import PaginatedResponse

router = APIRouter(prefix='/finance-tasks', tags=['Tarefas Financeiras'])


@router.get('', response_model=PaginatedResponse[FinanceTaskResponse])
async def list_finance_tasks(
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=200),
    status: str | None = Query('pending'),
    q: str | None = Query(None, max_length=80),
    auth=Depends(require_permission(PermissionCode.FINANCE_TASKS_VIEW)),
    db: AsyncSession = Depends(get_db),
):
    rows, total = await FinanceTaskService.list_tasks(
        db, skip=skip, limit=limit, status=status, q=q
    )
    items = [await FinanceTaskService.to_response(db, row) for row in rows]
    return PaginatedResponse(items=items, total=total, skip=skip, limit=limit)


@router.get('/by-code/{task_code}', response_model=FinanceTaskResponse)
async def get_finance_task_by_code(
    task_code: str,
    auth=Depends(require_permission(PermissionCode.FINANCE_TASKS_VIEW)),
    db: AsyncSession = Depends(get_db),
):
    try:
        task = await FinanceTaskService.get_by_code(db, task_code)
        return await FinanceTaskService.to_response(db, task)
    except WorkflowError as exc:
        raise workflow_http_error(exc) from exc


@router.get('/{task_id}', response_model=FinanceTaskResponse)
async def get_finance_task(
    task_id: UUID,
    auth=Depends(require_permission(PermissionCode.FINANCE_TASKS_VIEW)),
    db: AsyncSession = Depends(get_db),
):
    try:
        task = await FinanceTaskService.get_by_id(db, task_id)
        return await FinanceTaskService.to_response(db, task)
    except WorkflowError as exc:
        raise workflow_http_error(exc) from exc


@router.post('/{task_id}/confirm', response_model=FinanceTaskConfirmResult)
async def confirm_finance_task(
    task_id: UUID,
    payload: FinanceTaskConfirmRequest,
    auth=Depends(require_permission(PermissionCode.FINANCE_TASKS_CONFIRM)),
    db: AsyncSession = Depends(get_db),
):
    try:
        result = await FinanceTaskService.confirm(
            db,
            task_id=task_id,
            payload=payload,
            user_id=auth.user.id,
            user_permissions=set(auth.permissions),
        )
        await db.commit()
        return result
    except WorkflowError as exc:
        await db.rollback()
        raise workflow_http_error(exc) from exc
