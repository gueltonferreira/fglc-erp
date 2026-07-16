"""API REST do Approval Engine — prefix `/approvals`."""

from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.api.deps import require_permission
from app.core.database import get_db
from app.core.permissions import PermissionCode
from app.models.approvals import (
    ApprovalEscalationLevel,
    ApprovalEscalationPath,
    ApprovalOperation,
    ApprovalPolicy,
    ApprovalPolicyStep,
)
from app.modules.approvals.exceptions import ApprovalError
from app.modules.approvals.schemas import (
    DecideRequest,
    DelegationCreate,
    DelegationResponse,
    EscalationPathCreate,
    EscalationPathResponse,
    EscalationLevelResponse,
    KPIResponse,
    OperationCreate,
    OperationResponse,
    PolicyCreate,
    PolicyResponse,
    PolicyStepResponse,
    PolicyUpdate,
    ProcessSlaResponse,
    ReassignRequest,
    RequestResponse,
    TokenDecideRequest,
)
from app.modules.approvals.services.approval_service import ApprovalService
from app.modules.approvals.services.delegation_service import DelegationService
from app.modules.approvals.services.escalation_service import EscalationService
from app.schemas.common import MessageResponse, PaginatedResponse

router = APIRouter(prefix='/approvals', tags=['Aprovações'])


def _http(exc: ApprovalError) -> HTTPException:
    return HTTPException(status_code=exc.status_code, detail=exc.message)


# ── Inbox / requests ─────────────────────────────────────────────────────────


@router.get('/inbox', response_model=PaginatedResponse[RequestResponse])
async def list_inbox(
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=200),
    auth=Depends(require_permission(PermissionCode.APPROVALS_VIEW)),
    db: AsyncSession = Depends(get_db),
):
    items, total = await ApprovalService.list_inbox(db, auth.user, skip=skip, limit=limit)
    return PaginatedResponse(
        items=[ApprovalService.to_response(r) for r in items],
        total=total,
        skip=skip,
        limit=limit,
    )


@router.get('/requests', response_model=PaginatedResponse[RequestResponse])
async def list_requests(
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=200),
    status_filter: str | None = Query(None, alias='status'),
    operation: str | None = Query(None),
    search: str | None = Query(None, max_length=100),
    auth=Depends(require_permission(PermissionCode.APPROVALS_VIEW)),
    db: AsyncSession = Depends(get_db),
):
    _ = auth
    items, total = await ApprovalService.list_requests(
        db,
        status=status_filter,
        operation=operation,
        search=search,
        skip=skip,
        limit=limit,
    )
    return PaginatedResponse(
        items=[ApprovalService.to_response(r) for r in items],
        total=total,
        skip=skip,
        limit=limit,
    )


@router.get('/requests/{request_id}', response_model=RequestResponse)
async def get_request(
    request_id: UUID,
    auth=Depends(require_permission(PermissionCode.APPROVALS_VIEW)),
    db: AsyncSession = Depends(get_db),
):
    _ = auth
    request = await ApprovalService.get_request(db, request_id)
    if not request:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail='Pedido não encontrado')
    return ApprovalService.to_response(request)


@router.post('/requests/{request_id}/decide', response_model=RequestResponse)
async def decide_request(
    request_id: UUID,
    body: DecideRequest,
    auth=Depends(require_permission(PermissionCode.APPROVALS_DECIDE)),
    db: AsyncSession = Depends(get_db),
):
    try:
        request = await ApprovalService.decide(
            db,
            request_id,
            auth.user,
            action=body.action,
            comment=body.comment,
            expected_version=body.expected_version,
        )
        await db.commit()
        refreshed = await ApprovalService.get_request(db, request.id)
        return ApprovalService.to_response(refreshed or request)
    except ApprovalError as exc:
        await db.rollback()
        raise _http(exc) from exc


@router.post('/token/decide', response_model=RequestResponse)
async def decide_by_token(
    body: TokenDecideRequest,
    db: AsyncSession = Depends(get_db),
):
    """Decisão via token — actua como o assignee vinculado ao token."""
    try:
        request = await ApprovalService.decide_by_token(
            db,
            token=body.token,
            action=body.action,
            comment=body.comment,
        )
        await db.commit()
        refreshed = await ApprovalService.get_request(db, request.id)
        return ApprovalService.to_response(refreshed or request)
    except ApprovalError as exc:
        await db.rollback()
        raise _http(exc) from exc


@router.post('/requests/{request_id}/reassign', response_model=RequestResponse)
async def reassign_request(
    request_id: UUID,
    body: ReassignRequest,
    auth=Depends(require_permission(PermissionCode.APPROVALS_MANAGE)),
    db: AsyncSession = Depends(get_db),
):
    try:
        request = await ApprovalService.reassign_pending_steps(
            db,
            request_id,
            auth.user,
            resolver_type=body.resolver_type,
            resolver_value=body.resolver_value,
        )
        await db.commit()
        return ApprovalService.to_response(request)
    except ApprovalError as exc:
        await db.rollback()
        raise _http(exc) from exc


@router.post('/requests/{request_id}/cancel', response_model=RequestResponse)
async def cancel_request(
    request_id: UUID,
    reason: str | None = Query(None, max_length=500),
    auth=Depends(require_permission(PermissionCode.APPROVALS_REQUEST)),
    db: AsyncSession = Depends(get_db),
):
    try:
        request = await ApprovalService.cancel_request(
            db, request_id, auth.user, reason=reason
        )
        await db.commit()
        return ApprovalService.to_response(request)
    except ApprovalError as exc:
        await db.rollback()
        raise _http(exc) from exc


@router.post('/requests/{request_id}/execute', response_model=RequestResponse)
async def execute_request(
    request_id: UUID,
    auth=Depends(require_permission(PermissionCode.APPROVALS_MANAGE)),
    db: AsyncSession = Depends(get_db),
):
    """Reexecuta um pedido já aprovado (útil após falha de execução)."""
    try:
        request = await ApprovalService.get_request(db, request_id)
        if not request:
            raise ApprovalError('Pedido não encontrado', status_code=404)
        await ApprovalService.execute_approved(db, request, actor_id=auth.user.id)
        await db.commit()
        refreshed = await ApprovalService.get_request(db, request_id)
        return ApprovalService.to_response(refreshed or request)
    except ApprovalError as exc:
        await db.rollback()
        raise _http(exc) from exc


@router.get('/kpis', response_model=KPIResponse)
async def get_kpis(
    auth=Depends(require_permission(PermissionCode.APPROVALS_VIEW)),
    db: AsyncSession = Depends(get_db),
):
    return await ApprovalService.kpi(db, user_id=auth.user.id)


@router.post('/process-sla', response_model=ProcessSlaResponse)
async def process_sla(
    auth=Depends(require_permission(PermissionCode.APPROVALS_MANAGE)),
    db: AsyncSession = Depends(get_db),
):
    _ = auth
    count = await EscalationService.process_overdue(db)
    await db.commit()
    return ProcessSlaResponse(
        escalated=count,
        message=f'{count} pedido(s) escalado(s)',
    )


# ── Operations ───────────────────────────────────────────────────────────────


@router.get('/operations', response_model=list[OperationResponse])
async def list_operations(
    auth=Depends(require_permission(PermissionCode.APPROVALS_MANAGE)),
    db: AsyncSession = Depends(get_db),
):
    _ = auth
    result = await db.execute(
        select(ApprovalOperation)
        .where(ApprovalOperation.deleted_at.is_(None))
        .order_by(ApprovalOperation.module, ApprovalOperation.code)
    )
    return list(result.scalars().all())


@router.post('/operations', response_model=OperationResponse, status_code=201)
async def create_operation(
    body: OperationCreate,
    auth=Depends(require_permission(PermissionCode.APPROVALS_MANAGE)),
    db: AsyncSession = Depends(get_db),
):
    _ = auth
    existing = (
        await db.execute(
            select(ApprovalOperation).where(
                ApprovalOperation.code == body.code,
                ApprovalOperation.deleted_at.is_(None),
            )
        )
    ).scalar_one_or_none()
    if existing:
        raise HTTPException(status_code=409, detail='Código de operação já existe')
    op = ApprovalOperation(
        code=body.code,
        name=body.name,
        description=body.description,
        module=body.module,
        is_active=body.is_active,
    )
    db.add(op)
    await db.commit()
    await db.refresh(op)
    return op


# ── Policies ─────────────────────────────────────────────────────────────────


def _policy_response(policy: ApprovalPolicy) -> PolicyResponse:
    return PolicyResponse(
        id=policy.id,
        code=policy.code,
        name=policy.name,
        description=policy.description,
        operation_code=policy.operation_code,
        mode=policy.mode,
        is_active=policy.is_active,
        priority=policy.priority,
        conditions=policy.conditions,
        required_approvals=policy.required_approvals,
        sla_minutes=policy.sla_minutes,
        escalation_path_id=policy.escalation_path_id,
        auto_execute=policy.auto_execute,
        steps=[
            PolicyStepResponse(
                id=s.id,
                policy_id=s.policy_id,
                step_order=s.step_order,
                name=s.name,
                resolver_type=s.resolver_type,
                resolver_value=s.resolver_value,
                parallel_group=s.parallel_group,
                required_approvals=s.required_approvals,
                sla_minutes=s.sla_minutes,
            )
            for s in sorted(policy.steps, key=lambda x: x.step_order)
        ],
        created_at=policy.created_at,
        updated_at=policy.updated_at,
    )


@router.get('/policies', response_model=list[PolicyResponse])
async def list_policies(
    auth=Depends(require_permission(PermissionCode.APPROVALS_MANAGE)),
    db: AsyncSession = Depends(get_db),
):
    _ = auth
    result = await db.execute(
        select(ApprovalPolicy)
        .options(selectinload(ApprovalPolicy.steps))
        .where(ApprovalPolicy.deleted_at.is_(None))
        .order_by(ApprovalPolicy.priority.asc(), ApprovalPolicy.code)
    )
    return [_policy_response(p) for p in result.scalars().unique().all()]


@router.post('/policies', response_model=PolicyResponse, status_code=201)
async def create_policy(
    body: PolicyCreate,
    auth=Depends(require_permission(PermissionCode.APPROVALS_MANAGE)),
    db: AsyncSession = Depends(get_db),
):
    _ = auth
    existing = (
        await db.execute(
            select(ApprovalPolicy).where(
                ApprovalPolicy.code == body.code,
                ApprovalPolicy.deleted_at.is_(None),
            )
        )
    ).scalar_one_or_none()
    if existing:
        raise HTTPException(status_code=409, detail='Código de política já existe')
    policy = ApprovalPolicy(
        code=body.code,
        name=body.name,
        description=body.description,
        operation_code=body.operation_code,
        mode=body.mode,
        is_active=body.is_active,
        priority=body.priority,
        conditions=body.conditions,
        required_approvals=body.required_approvals,
        sla_minutes=body.sla_minutes,
        escalation_path_id=body.escalation_path_id,
        auto_execute=body.auto_execute,
    )
    db.add(policy)
    await db.flush()
    for step in body.steps:
        db.add(
            ApprovalPolicyStep(
                policy_id=policy.id,
                step_order=step.step_order,
                name=step.name,
                resolver_type=step.resolver_type,
                resolver_value=step.resolver_value,
                parallel_group=step.parallel_group,
                required_approvals=step.required_approvals,
                sla_minutes=step.sla_minutes,
            )
        )
    await db.commit()
    loaded = (
        await db.execute(
            select(ApprovalPolicy)
            .options(selectinload(ApprovalPolicy.steps))
            .where(ApprovalPolicy.id == policy.id)
        )
    ).scalar_one()
    return _policy_response(loaded)


@router.patch('/policies/{policy_id}', response_model=PolicyResponse)
async def update_policy(
    policy_id: UUID,
    body: PolicyUpdate,
    auth=Depends(require_permission(PermissionCode.APPROVALS_MANAGE)),
    db: AsyncSession = Depends(get_db),
):
    _ = auth
    result = await db.execute(
        select(ApprovalPolicy)
        .options(selectinload(ApprovalPolicy.steps))
        .where(ApprovalPolicy.id == policy_id, ApprovalPolicy.deleted_at.is_(None))
    )
    policy = result.scalar_one_or_none()
    if not policy:
        raise HTTPException(status_code=404, detail='Política não encontrada')

    data = body.model_dump(exclude_unset=True)
    steps_data = data.pop('steps', None)
    for key, value in data.items():
        setattr(policy, key, value)

    if steps_data is not None:
        for step in list(policy.steps):
            step.soft_delete()
        await db.flush()
        for step in steps_data:
            db.add(
                ApprovalPolicyStep(
                    policy_id=policy.id,
                    step_order=step['step_order'],
                    name=step['name'],
                    resolver_type=step['resolver_type'],
                    resolver_value=step['resolver_value'],
                    parallel_group=step.get('parallel_group'),
                    required_approvals=step.get('required_approvals', 1),
                    sla_minutes=step.get('sla_minutes'),
                )
            )
    await db.commit()
    loaded = (
        await db.execute(
            select(ApprovalPolicy)
            .options(selectinload(ApprovalPolicy.steps))
            .where(ApprovalPolicy.id == policy_id)
        )
    ).scalar_one()
    # Filter soft-deleted steps for response
    loaded.steps = [s for s in loaded.steps if s.deleted_at is None]
    return _policy_response(loaded)


# ── Escalation paths ─────────────────────────────────────────────────────────


def _path_response(path: ApprovalEscalationPath) -> EscalationPathResponse:
    return EscalationPathResponse(
        id=path.id,
        code=path.code,
        name=path.name,
        description=path.description,
        is_active=path.is_active,
        levels=[
            EscalationLevelResponse(
                id=lv.id,
                path_id=lv.path_id,
                level_order=lv.level_order,
                resolver_type=lv.resolver_type,
                resolver_value=lv.resolver_value,
                sla_minutes=lv.sla_minutes,
            )
            for lv in sorted(path.levels, key=lambda x: x.level_order)
            if lv.deleted_at is None
        ],
        created_at=path.created_at,
        updated_at=path.updated_at,
    )


@router.get('/escalation-paths', response_model=list[EscalationPathResponse])
async def list_escalation_paths(
    auth=Depends(require_permission(PermissionCode.APPROVALS_MANAGE)),
    db: AsyncSession = Depends(get_db),
):
    _ = auth
    result = await db.execute(
        select(ApprovalEscalationPath)
        .options(selectinload(ApprovalEscalationPath.levels))
        .where(ApprovalEscalationPath.deleted_at.is_(None))
        .order_by(ApprovalEscalationPath.code)
    )
    return [_path_response(p) for p in result.scalars().unique().all()]


@router.post('/escalation-paths', response_model=EscalationPathResponse, status_code=201)
async def create_escalation_path(
    body: EscalationPathCreate,
    auth=Depends(require_permission(PermissionCode.APPROVALS_MANAGE)),
    db: AsyncSession = Depends(get_db),
):
    _ = auth
    existing = (
        await db.execute(
            select(ApprovalEscalationPath).where(
                ApprovalEscalationPath.code == body.code,
                ApprovalEscalationPath.deleted_at.is_(None),
            )
        )
    ).scalar_one_or_none()
    if existing:
        raise HTTPException(status_code=409, detail='Código de path já existe')
    path = ApprovalEscalationPath(
        code=body.code,
        name=body.name,
        description=body.description,
        is_active=body.is_active,
    )
    db.add(path)
    await db.flush()
    for level in body.levels:
        db.add(
            ApprovalEscalationLevel(
                path_id=path.id,
                level_order=level.level_order,
                resolver_type=level.resolver_type,
                resolver_value=level.resolver_value,
                sla_minutes=level.sla_minutes,
            )
        )
    await db.commit()
    loaded = (
        await db.execute(
            select(ApprovalEscalationPath)
            .options(selectinload(ApprovalEscalationPath.levels))
            .where(ApprovalEscalationPath.id == path.id)
        )
    ).scalar_one()
    return _path_response(loaded)


# ── Delegations ──────────────────────────────────────────────────────────────


@router.get('/delegations', response_model=list[DelegationResponse])
async def list_delegations(
    auth=Depends(require_permission(PermissionCode.APPROVALS_MANAGE)),
    db: AsyncSession = Depends(get_db),
):
    _ = auth
    items = await DelegationService.list_active(db)
    return [DelegationService.to_response(d) for d in items]


@router.post('/delegations', response_model=DelegationResponse, status_code=201)
async def create_delegation(
    body: DelegationCreate,
    auth=Depends(require_permission(PermissionCode.APPROVALS_MANAGE)),
    db: AsyncSession = Depends(get_db),
):
    from app.models.approvals import ApprovalDelegation

    try:
        delegation = await DelegationService.create(db, body, actor_id=auth.user.id)
        await db.commit()
        loaded = (
            await db.execute(
                select(ApprovalDelegation)
                .options(
                    selectinload(ApprovalDelegation.from_user),
                    selectinload(ApprovalDelegation.to_user),
                )
                .where(ApprovalDelegation.id == delegation.id)
            )
        ).scalar_one()
        return DelegationService.to_response(loaded)
    except ApprovalError as exc:
        await db.rollback()
        raise _http(exc) from exc


@router.delete('/delegations/{delegation_id}', response_model=MessageResponse)
async def deactivate_delegation(
    delegation_id: UUID,
    auth=Depends(require_permission(PermissionCode.APPROVALS_MANAGE)),
    db: AsyncSession = Depends(get_db),
):
    try:
        await DelegationService.deactivate(db, delegation_id, actor_id=auth.user.id)
        await db.commit()
        return MessageResponse(message='Delegação desactivada')
    except ApprovalError as exc:
        await db.rollback()
        raise _http(exc) from exc
