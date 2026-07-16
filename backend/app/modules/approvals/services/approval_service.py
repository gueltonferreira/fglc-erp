"""Serviço principal de pedidos, decisões e execução."""

from __future__ import annotations

from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.audit_service import AuditService
from app.models.approvals import (
    ApprovalDecision,
    ApprovalExecution,
    ApprovalRequest,
    ApprovalRequestStep,
)
from app.models.user import User
from app.modules.approvals.constants import (
    ApprovalMode,
    ApprovalStatus,
    DecideAction,
    NotificationEvent,
    StepStatus,
)
from app.modules.approvals.exceptions import ApprovalError
from app.modules.approvals.handler_registry import HandlerRegistry
from app.modules.approvals.schemas import (
    DecisionResponse,
    ExecutionResponse,
    KPIResponse,
    RequestResponse,
    RequestStepResponse,
)
from app.modules.approvals.services.assignee_resolver import AssigneeResolver
from app.modules.approvals.services.gateway import ApprovalGateway
from app.modules.approvals.services.notification_adapter import NotificationAdapter


class ApprovalService:
    _REQUEST_LOAD = (
        selectinload(ApprovalRequest.steps).selectinload(ApprovalRequestStep.assignee),
        selectinload(ApprovalRequest.decisions).selectinload(ApprovalDecision.actor),
        selectinload(ApprovalRequest.execution),
        selectinload(ApprovalRequest.requested_by),
        selectinload(ApprovalRequest.policy),
    )

    @staticmethod
    async def get_request(db: AsyncSession, request_id: UUID) -> ApprovalRequest | None:
        result = await db.execute(
            select(ApprovalRequest)
            .options(*ApprovalService._REQUEST_LOAD)
            .where(ApprovalRequest.id == request_id, ApprovalRequest.deleted_at.is_(None))
        )
        return result.scalar_one_or_none()

    @staticmethod
    async def list_inbox(
        db: AsyncSession,
        user: User,
        *,
        skip: int = 0,
        limit: int = 50,
    ) -> tuple[list[ApprovalRequest], int]:
        pending_steps = (
            await db.execute(
                select(ApprovalRequestStep)
                .where(
                    ApprovalRequestStep.status == StepStatus.PENDING,
                    ApprovalRequestStep.deleted_at.is_(None),
                )
            )
        ).scalars().all()

        matching_request_ids: set[UUID] = set()
        for step in pending_steps:
            if await ApprovalService._user_can_act_on_step(db, user, step):
                matching_request_ids.add(step.request_id)

        if not matching_request_ids:
            return [], 0

        total = (
            await db.execute(
                select(func.count())
                .select_from(ApprovalRequest)
                .where(
                    ApprovalRequest.id.in_(matching_request_ids),
                    ApprovalRequest.status.in_(
                        [ApprovalStatus.PENDING, ApprovalStatus.ESCALATED]
                    ),
                    ApprovalRequest.deleted_at.is_(None),
                )
            )
        ).scalar_one()

        result = await db.execute(
            select(ApprovalRequest)
            .options(*ApprovalService._REQUEST_LOAD)
            .where(
                ApprovalRequest.id.in_(matching_request_ids),
                ApprovalRequest.status.in_(
                    [ApprovalStatus.PENDING, ApprovalStatus.ESCALATED]
                ),
                ApprovalRequest.deleted_at.is_(None),
            )
            .order_by(ApprovalRequest.sla_deadline_at.asc().nullslast(), ApprovalRequest.created_at.desc())
            .offset(skip)
            .limit(limit)
        )
        return list(result.scalars().unique().all()), int(total)

    @staticmethod
    async def list_requests(
        db: AsyncSession,
        *,
        status: str | None = None,
        operation: str | None = None,
        search: str | None = None,
        skip: int = 0,
        limit: int = 50,
    ) -> tuple[list[ApprovalRequest], int]:
        filters = [ApprovalRequest.deleted_at.is_(None)]
        if status:
            filters.append(ApprovalRequest.status == status)
        if operation:
            filters.append(ApprovalRequest.operation_code == operation)
        if search:
            term = f'%{search.strip()}%'
            filters.append(
                or_(
                    ApprovalRequest.reference_number.ilike(term),
                    ApprovalRequest.operation_code.ilike(term),
                    ApprovalRequest.notes.ilike(term),
                )
            )

        total = (
            await db.execute(
                select(func.count()).select_from(ApprovalRequest).where(*filters)
            )
        ).scalar_one()

        result = await db.execute(
            select(ApprovalRequest)
            .options(*ApprovalService._REQUEST_LOAD)
            .where(*filters)
            .order_by(ApprovalRequest.created_at.desc())
            .offset(skip)
            .limit(limit)
        )
        return list(result.scalars().unique().all()), int(total)

    @staticmethod
    def _check_lock_version(request: ApprovalRequest, expected_version: int | None) -> None:
        if expected_version is not None and request.lock_version != expected_version:
            raise ApprovalError(
                f'Conflito de versão — esperado {expected_version}, actual {request.lock_version}',
                status_code=409,
            )

    @staticmethod
    def _bump_lock_version(request: ApprovalRequest) -> None:
        request.lock_version = (request.lock_version or 1) + 1

    @staticmethod
    async def decide(
        db: AsyncSession,
        request_id: UUID,
        actor: User,
        *,
        action: str,
        comment: str | None = None,
        expected_version: int | None = None,
        skip_self_approval_check: bool = False,
    ) -> ApprovalRequest:
        action_norm = (action or '').strip().lower()
        if action_norm not in {DecideAction.APPROVE, DecideAction.REJECT}:
            raise ApprovalError('Acção inválida — use approve ou reject')

        from app.platform.invariants.compat import run_or_workflow
        from app.platform.invariants.context import InvariantContext
        from app.platform.invariants.engine import InvariantEngine
        from app.platform.invariants.operations import InvariantOperation

        await run_or_workflow(
            InvariantEngine.assert_operation(
                db,
                InvariantOperation.APPROVAL_DECIDE,
                InvariantContext(
                    approval_request_id=request_id,
                    user_id=actor.id,
                ),
            )
        )

        request = await ApprovalService.get_request(db, request_id)
        if not request:
            raise ApprovalError('Pedido de aprovação não encontrado', status_code=404)
        if request.status not in {ApprovalStatus.PENDING, ApprovalStatus.ESCALATED}:
            raise ApprovalError(
                f'Pedido já decidido (status={request.status})',
                status_code=409,
            )

        ApprovalService._check_lock_version(request, expected_version)

        if not skip_self_approval_check and actor.id == request.requested_by_id:
            raise ApprovalError(
                'Auto-aprovação não permitida — o solicitante não pode decidir o próprio pedido',
                status_code=403,
            )

        # Zentra rule: development.create is decided only by PLATFORM_ADMIN.
        from app.core.permissions import RoleCode
        from app.modules.approvals.constants import OperationCode

        op_code = request.operation_code or f'{request.entity}.{request.action}'
        if op_code == OperationCode.DEVELOPMENT_CREATE:
            role_code = None
            if actor.role_id:
                from app.models.rbac import Role

                role = await db.get(Role, actor.role_id)
                role_code = role.code if role else None
            if role_code != RoleCode.PLATFORM_ADMIN:
                raise ApprovalError(
                    'Apenas PLATFORM_ADMIN (Zentra) pode aprovar criação de empreendimentos',
                    status_code=403,
                )

        step = ApprovalService._current_pending_step_for_actor(request, actor)
        if step is None:
            # Fall back: find any pending step the actor can act on
            for candidate in request.steps:
                if candidate.status != StepStatus.PENDING:
                    continue
                if await ApprovalService._user_can_act_on_step(db, actor, candidate):
                    step = candidate
                    break
        if step is None:
            raise ApprovalError(
                'Não tem permissão para decidir neste passo',
                status_code=403,
            )
        if not await ApprovalService._user_can_act_on_step(db, actor, step):
            raise ApprovalError(
                'Não tem permissão para decidir neste passo',
                status_code=403,
            )

        if action_norm == DecideAction.REJECT:
            await ApprovalService._reject(db, request, step, actor, comment)
        else:
            await ApprovalService._approve(db, request, step, actor, comment)

        ApprovalService._bump_lock_version(request)
        await db.flush()

        refreshed = await ApprovalService.get_request(db, request_id)
        assert refreshed is not None
        return refreshed

    @staticmethod
    async def decide_by_token(
        db: AsyncSession,
        *,
        token: str,
        action: str,
        comment: str | None = None,
    ) -> ApprovalRequest:
        now = datetime.now(UTC)
        result = await db.execute(
            select(ApprovalRequest)
            .options(*ApprovalService._REQUEST_LOAD)
            .where(
                ApprovalRequest.approval_token == token,
                ApprovalRequest.deleted_at.is_(None),
            )
        )
        request = result.scalar_one_or_none()
        if not request:
            raise ApprovalError('Token de aprovação inválido', status_code=404)
        if request.token_expires_at and request.token_expires_at < now:
            raise ApprovalError('Token de aprovação expirado', status_code=410)
        if not request.token_assignee_id:
            raise ApprovalError('Token sem assignee vinculado', status_code=422)

        actor = await db.get(User, request.token_assignee_id)
        if not actor or actor.deleted_at is not None:
            raise ApprovalError('Assignee do token não encontrado', status_code=422)

        return await ApprovalService.decide(
            db,
            request.id,
            actor,
            action=action,
            comment=comment,
            expected_version=request.lock_version,
            skip_self_approval_check=True,
        )

    @staticmethod
    async def reassign_pending_steps(
        db: AsyncSession,
        request_id: UUID,
        actor: User,
        *,
        resolver_type: str,
        resolver_value: str,
    ) -> ApprovalRequest:
        from app.modules.approvals.services.escalation_service import EscalationService

        request = await ApprovalService.get_request(db, request_id)
        if not request:
            raise ApprovalError('Pedido de aprovação não encontrado', status_code=404)
        if request.status not in {ApprovalStatus.PENDING, ApprovalStatus.ESCALATED}:
            raise ApprovalError('Só pedidos pendentes podem ser reassignados', status_code=409)

        pending_steps = [
            s
            for s in request.steps
            if s.status == StepStatus.PENDING and s.deleted_at is None
        ]
        if not pending_steps:
            raise ApprovalError('Nenhum passo pendente para reassignar', status_code=422)

        policy = request.policy
        policy_sla = (policy.sla_minutes if policy else None) or 240
        notify_ids: set[UUID] = set()
        for step in pending_steps:
            step.resolver_type = resolver_type
            step.resolver_value = resolver_value
            step.delegated_from_id = None
            await EscalationService._reassign_step(db, step, sla_minutes=policy_sla)
            if step.assignee_user_id:
                notify_ids.add(step.assignee_user_id)

        await ApprovalGateway._refresh_token_binding(db, request, steps=list(request.steps))
        ApprovalService._bump_lock_version(request)
        await db.flush()

        await AuditService.log(
            db,
            user_id=actor.id,
            action='approval.reassign',
            entity_name='approval_request',
            entity_id=request.id,
            new_values={
                'resolver_type': resolver_type,
                'resolver_value': resolver_value,
                'reassignment_counts': {
                    str(s.id): s.reassignment_count for s in pending_steps
                },
            },
        )
        await NotificationAdapter.notify_event(
            db,
            NotificationEvent.REQUEST_CREATED,
            request,
            notify_ids,
            extra_body=(
                f'{request.reference_number} reassignado para '
                f'{resolver_type}:{resolver_value}'
            ),
        )

        refreshed = await ApprovalService.get_request(db, request_id)
        assert refreshed is not None
        return refreshed

    @staticmethod
    def _current_pending_step_for_actor(
        request: ApprovalRequest,
        actor: User,
    ) -> ApprovalRequestStep | None:
        for step in request.steps:
            if step.status != StepStatus.PENDING:
                continue
            if step.assignee_user_id == actor.id:
                return step
        return None

    @staticmethod
    async def _user_can_act_on_step(
        db: AsyncSession,
        user: User,
        step: ApprovalRequestStep,
    ) -> bool:
        if step.assignee_user_id and step.assignee_user_id == user.id:
            return True
        if step.delegated_from_id and step.assignee_user_id == user.id:
            return True
        return await AssigneeResolver.user_matches_resolver(
            db,
            user,
            step.resolver_type,
            step.resolver_value,
            account_delegation=True,
        )

    @staticmethod
    async def _reject(
        db: AsyncSession,
        request: ApprovalRequest,
        step: ApprovalRequestStep,
        actor: User,
        comment: str | None,
    ) -> None:
        now = datetime.now(UTC)
        step.status = StepStatus.REJECTED
        step.completed_at = now
        request.status = ApprovalStatus.REJECTED
        request.decided_at = now
        request.rejection_reason = comment

        for other in request.steps:
            if other.id != step.id and other.status in {StepStatus.PENDING, StepStatus.WAITING}:
                other.status = StepStatus.SKIPPED
                other.completed_at = now

        db.add(
            ApprovalDecision(
                request_id=request.id,
                step_id=step.id,
                actor_id=actor.id,
                action=DecideAction.REJECT,
                comment=comment,
            )
        )
        await db.flush()
        await AuditService.log(
            db,
            user_id=actor.id,
            action='approval.reject',
            entity_name='approval_request',
            entity_id=request.id,
            new_values={'status': ApprovalStatus.REJECTED, 'comment': comment},
        )
        await NotificationAdapter.notify_event(
            db,
            NotificationEvent.REJECTED,
            request,
            {request.requested_by_id},
            extra_body=f'{request.reference_number} rejeitado por {actor.full_name}',
        )

    @staticmethod
    async def _approve(
        db: AsyncSession,
        request: ApprovalRequest,
        step: ApprovalRequestStep,
        actor: User,
        comment: str | None,
    ) -> None:
        step.approval_count = (step.approval_count or 0) + 1
        db.add(
            ApprovalDecision(
                request_id=request.id,
                step_id=step.id,
                actor_id=actor.id,
                action=DecideAction.APPROVE,
                comment=comment,
            )
        )
        await db.flush()
        await AuditService.log(
            db,
            user_id=actor.id,
            action='approval.approve',
            entity_name='approval_request',
            entity_id=request.id,
            new_values={
                'step_id': str(step.id),
                'approval_count': step.approval_count,
                'comment': comment,
            },
        )
        await NotificationAdapter.notify_event(
            db,
            NotificationEvent.DECISION,
            request,
            {request.requested_by_id},
            extra_body=f'{request.reference_number} aprovado (passo) por {actor.full_name}',
        )

        if step.approval_count < (step.required_approvals or 1):
            await db.flush()
            return

        now = datetime.now(UTC)
        step.status = StepStatus.APPROVED
        step.completed_at = now
        await db.flush()

        await ApprovalService._advance_after_step(db, request, step)

    @staticmethod
    async def _advance_after_step(
        db: AsyncSession,
        request: ApprovalRequest,
        completed_step: ApprovalRequestStep,
    ) -> None:
        # Reload steps
        steps = sorted(request.steps, key=lambda s: s.step_order)
        mode = request.mode or ApprovalMode.SEQUENTIAL

        if mode == ApprovalMode.PARALLEL:
            if all(
                s.status in {StepStatus.APPROVED, StepStatus.SKIPPED}
                for s in steps
            ):
                await ApprovalService._complete_approved(db, request)
            return

        # Sequential — wait for parallel group peers
        group = completed_step.parallel_group
        if group is not None:
            peers = [s for s in steps if s.parallel_group == group]
            if not all(s.status in {StepStatus.APPROVED, StepStatus.SKIPPED} for s in peers):
                return
            next_candidates = [
                s
                for s in steps
                if s.status == StepStatus.WAITING
                and (s.parallel_group is None or s.parallel_group != group)
                and s.step_order > max(p.step_order for p in peers)
            ]
        else:
            next_candidates = [
                s for s in steps if s.status == StepStatus.WAITING and s.step_order > completed_step.step_order
            ]

        if not next_candidates:
            # No more waiting — ensure all done
            if all(
                s.status in {StepStatus.APPROVED, StepStatus.SKIPPED}
                for s in steps
            ):
                await ApprovalService._complete_approved(db, request)
            return

        next_order = min(s.step_order for s in next_candidates)
        next_step = next(s for s in next_candidates if s.step_order == next_order)
        if next_step.parallel_group is not None:
            to_activate = [
                s
                for s in next_candidates
                if s.parallel_group == next_step.parallel_group
            ]
        else:
            to_activate = [next_step]

        policy = request.policy
        policy_sla = (policy.sla_minutes if policy else None) or 240
        notify_ids: set[UUID] = set()
        for step in to_activate:
            await ApprovalGateway._activate_step(db, step, sla_minutes=policy_sla)
            if step.assignee_user_id:
                notify_ids.add(step.assignee_user_id)
        request.current_step_order = min(s.step_order for s in to_activate)
        request.status = ApprovalStatus.PENDING
        await ApprovalGateway._refresh_token_binding(db, request, steps=list(request.steps))
        await db.flush()
        await NotificationAdapter.notify_event(
            db,
            NotificationEvent.REQUEST_CREATED,
            request,
            notify_ids,
            extra_body=f'{request.reference_number} avançou para o passo {request.current_step_order}',
        )

    @staticmethod
    async def _complete_approved(db: AsyncSession, request: ApprovalRequest) -> None:
        now = datetime.now(UTC)
        request.status = ApprovalStatus.APPROVED
        request.decided_at = now
        await db.flush()
        await AuditService.log(
            db,
            user_id=None,
            action='approval.approved',
            entity_name='approval_request',
            entity_id=request.id,
            new_values={'status': ApprovalStatus.APPROVED},
        )
        await NotificationAdapter.notify_event(
            db,
            NotificationEvent.APPROVED,
            request,
            {request.requested_by_id},
        )

        policy = request.policy
        auto_execute = True if policy is None else bool(policy.auto_execute)
        if auto_execute and HandlerRegistry.has(request.operation_code):
            try:
                await ApprovalService.execute_approved(db, request)
            except ApprovalError:
                # Aprovação ficou registada; execução falhou e ficou em approval_executions.
                # Não reverter a decisão — permite reexecução manual / correção do subject.
                pass

    @staticmethod
    async def execute_approved(
        db: AsyncSession,
        request: ApprovalRequest,
        *,
        actor_id: UUID | None = None,
        expected_version: int | None = None,
    ) -> ApprovalExecution:
        if request.execution and request.status == ApprovalStatus.EXECUTED:
            if request.execution.status == 'success':
                return request.execution

        if request.status not in {ApprovalStatus.APPROVED, ApprovalStatus.EXECUTED}:
            if request.execution:
                return request.execution
            raise ApprovalError(
                f'Só pedidos aprovados podem ser executados (status={request.status})'
            )

        ApprovalService._check_lock_version(request, expected_version)

        handler = HandlerRegistry.get(request.operation_code)
        if handler is None:
            raise ApprovalError(
                f'Sem handler registado para {request.operation_code}',
                status_code=409,
            )

        executor = actor_id or request.requested_by_id
        try:
            result_payload = await handler(db, request, executor)
            if request.execution and request.execution.status == 'failed':
                execution = request.execution
                execution.executed_by_id = executor
                execution.status = 'success'
                execution.result_payload = result_payload or {}
                execution.error_message = None
            else:
                execution = ApprovalExecution(
                    request_id=request.id,
                    executed_by_id=executor,
                    status='success',
                    result_payload=result_payload or {},
                )
                db.add(execution)
            request.status = ApprovalStatus.EXECUTED
            request.executed_at = datetime.now(UTC)
            ApprovalService._bump_lock_version(request)
            await db.flush()
            await AuditService.log(
                db,
                user_id=executor,
                action='approval.execute',
                entity_name='approval_request',
                entity_id=request.id,
                new_values={'status': ApprovalStatus.EXECUTED, 'result': result_payload},
            )
            await NotificationAdapter.notify_event(
                db,
                NotificationEvent.EXECUTED,
                request,
                {request.requested_by_id},
            )
            return execution
        except Exception as exc:
            if request.execution and request.execution.status == 'failed':
                execution = request.execution
                execution.executed_by_id = executor
                execution.error_message = str(exc)[:2000]
            else:
                execution = ApprovalExecution(
                    request_id=request.id,
                    executed_by_id=executor,
                    status='failed',
                    result_payload=None,
                    error_message=str(exc)[:2000],
                )
                db.add(execution)
            await db.flush()
            await AuditService.log(
                db,
                user_id=executor,
                action='approval.execute_failed',
                entity_name='approval_request',
                entity_id=request.id,
                new_values={'error': str(exc)[:500]},
            )
            raise ApprovalError(f'Falha na execução: {exc}') from exc

    @staticmethod
    async def cancel_request(
        db: AsyncSession,
        request_id: UUID,
        actor: User,
        *,
        reason: str | None = None,
    ) -> ApprovalRequest:
        request = await ApprovalService.get_request(db, request_id)
        if not request:
            raise ApprovalError('Pedido de aprovação não encontrado', status_code=404)
        if request.status not in {ApprovalStatus.PENDING, ApprovalStatus.ESCALATED}:
            raise ApprovalError('Só pedidos pendentes podem ser cancelados')
        if actor.id != request.requested_by_id and not actor.is_superuser:
            raise ApprovalError(
                'Apenas o solicitante ou um administrador pode cancelar',
                status_code=403,
            )

        now = datetime.now(UTC)
        request.status = ApprovalStatus.CANCELLED
        request.decided_at = now
        request.rejection_reason = reason
        ApprovalService._bump_lock_version(request)
        for step in request.steps:
            if step.status in {StepStatus.PENDING, StepStatus.WAITING}:
                step.status = StepStatus.SKIPPED
                step.completed_at = now

        db.add(
            ApprovalDecision(
                request_id=request.id,
                step_id=None,
                actor_id=actor.id,
                action='cancel',
                comment=reason,
            )
        )
        await db.flush()
        await AuditService.log(
            db,
            user_id=actor.id,
            action='approval.cancel',
            entity_name='approval_request',
            entity_id=request.id,
            new_values={'status': ApprovalStatus.CANCELLED, 'reason': reason},
        )
        await NotificationAdapter.notify_event(
            db,
            NotificationEvent.CANCELLED,
            request,
            {
                *(s.assignee_user_id for s in request.steps if s.assignee_user_id),
            },
        )
        refreshed = await ApprovalService.get_request(db, request_id)
        assert refreshed is not None
        return refreshed

    @staticmethod
    async def kpi(db: AsyncSession, user_id: UUID | None = None) -> KPIResponse:
        base = [ApprovalRequest.deleted_at.is_(None)]
        if user_id:
            base.append(ApprovalRequest.requested_by_id == user_id)

        async def _count(status: str) -> int:
            return int(
                (
                    await db.execute(
                        select(func.count())
                        .select_from(ApprovalRequest)
                        .where(*base, ApprovalRequest.status == status)
                    )
                ).scalar_one()
            )

        now = datetime.now(UTC)
        overdue = int(
            (
                await db.execute(
                    select(func.count())
                    .select_from(ApprovalRequest)
                    .where(
                        *base,
                        ApprovalRequest.status.in_(
                            [ApprovalStatus.PENDING, ApprovalStatus.ESCALATED]
                        ),
                        ApprovalRequest.sla_deadline_at.is_not(None),
                        ApprovalRequest.sla_deadline_at < now,
                    )
                )
            ).scalar_one()
        )

        avg_hours = (
            await db.execute(
                select(
                    func.avg(
                        func.extract(
                            'epoch',
                            ApprovalRequest.decided_at - ApprovalRequest.created_at,
                        )
                        / 3600.0
                    )
                ).where(
                    *base,
                    ApprovalRequest.decided_at.is_not(None),
                )
            )
        ).scalar_one()

        inbox_count = 0
        if user_id:
            user = await db.get(User, user_id)
            if user:
                _, inbox_count = await ApprovalService.list_inbox(db, user, skip=0, limit=1)

        return KPIResponse(
            pending=await _count(ApprovalStatus.PENDING),
            approved=await _count(ApprovalStatus.APPROVED),
            rejected=await _count(ApprovalStatus.REJECTED),
            executed=await _count(ApprovalStatus.EXECUTED),
            cancelled=await _count(ApprovalStatus.CANCELLED),
            escalated=await _count(ApprovalStatus.ESCALATED),
            overdue=overdue,
            inbox_count=inbox_count,
            avg_decision_hours=float(avg_hours) if avg_hours is not None else None,
        )

    @staticmethod
    def to_response(request: ApprovalRequest) -> RequestResponse:
        steps = [
            RequestStepResponse(
                id=s.id,
                request_id=s.request_id,
                step_order=s.step_order,
                name=s.name,
                status=s.status,
                resolver_type=s.resolver_type,
                resolver_value=s.resolver_value,
                parallel_group=s.parallel_group,
                required_approvals=s.required_approvals,
                approval_count=s.approval_count,
                assignee_user_id=s.assignee_user_id,
                assignee_name=s.assignee.full_name if s.assignee else None,
                delegated_from_id=s.delegated_from_id,
                sla_deadline_at=s.sla_deadline_at,
                completed_at=s.completed_at,
                reassignment_count=s.reassignment_count,
            )
            for s in sorted(request.steps, key=lambda x: x.step_order)
        ]
        decisions = [
            DecisionResponse(
                id=d.id,
                request_id=d.request_id,
                step_id=d.step_id,
                actor_id=d.actor_id,
                actor_name=d.actor.full_name if d.actor else None,
                action=d.action,
                comment=d.comment,
                created_at=d.created_at,
            )
            for d in request.decisions
        ]
        execution = None
        if request.execution:
            execution = ExecutionResponse(
                id=request.execution.id,
                request_id=request.execution.request_id,
                executed_by_id=request.execution.executed_by_id,
                status=request.execution.status,
                result_payload=request.execution.result_payload,
                error_message=request.execution.error_message,
                created_at=request.execution.created_at,
            )
        return RequestResponse(
            id=request.id,
            reference_number=request.reference_number,
            entity=request.entity,
            action=request.action,
            operation_code=request.operation_code,
            request_metadata=request.request_metadata,
            lock_version=request.lock_version,
            approval_token=request.approval_token,
            token_expires_at=request.token_expires_at,
            idempotency_key=request.idempotency_key,
            policy_id=request.policy_id,
            subject_type=request.subject_type,
            subject_id=request.subject_id,
            status=request.status,
            mode=request.mode,
            requested_by_id=request.requested_by_id,
            requested_by_name=request.requested_by.full_name if request.requested_by else None,
            payload=request.payload,
            context_snapshot=request.context_snapshot,
            current_step_order=request.current_step_order,
            escalation_level=request.escalation_level,
            sla_deadline_at=request.sla_deadline_at,
            decided_at=request.decided_at,
            executed_at=request.executed_at,
            rejection_reason=request.rejection_reason,
            notes=request.notes,
            amount=request.amount,
            steps=steps,
            decisions=decisions,
            execution=execution,
            created_at=request.created_at,
            updated_at=request.updated_at,
        )
