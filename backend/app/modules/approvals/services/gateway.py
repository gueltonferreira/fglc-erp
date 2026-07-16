"""Gateway de entrada: decide se a operação precisa de aprovação."""

from __future__ import annotations

import secrets
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from typing import Any
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.audit_service import AuditService
from app.models.approvals import (
    ApprovalPolicy,
    ApprovalRequest,
    ApprovalRequestStep,
)
from app.models.user import User
from app.modules.approvals.constants import (
    DEFAULT_SLA_MINUTES,
    ApprovalMode,
    ApprovalStatus,
    GatewayStatus,
    NotificationEvent,
    StepStatus,
)
from app.modules.approvals.exceptions import ApprovalError
from app.modules.approvals.services.assignee_resolver import AssigneeResolver
from app.modules.approvals.services.notification_adapter import NotificationAdapter
from app.modules.approvals.services.policy_engine import PolicyEngine

_TOKEN_TTL_DAYS = 7


@dataclass(slots=True)
class ApprovalGatewayResult:
    status: str
    request_id: UUID | None = None
    message: str = ''
    execution_result: dict[str, Any] | None = None
    reference_number: str | None = None
    approval_token: str | None = None
    entity: str | None = None
    action: str | None = None
    lock_version: int | None = None


class ApprovalGateway:
    """Ponto único de submissão. AUTO_EXECUTED = caller executa normalmente."""

    @staticmethod
    def resolve_operation_fields(
        *,
        operation_code: str | None = None,
        entity: str | None = None,
        action: str | None = None,
    ) -> tuple[str, str, str]:
        if operation_code:
            parts = operation_code.split('.', 1)
            ent = parts[0]
            act = parts[1] if len(parts) > 1 else operation_code
            return ent, act, operation_code
        if entity and action:
            return entity, action, f'{entity}.{action}'
        raise ApprovalError(
            'operation_code ou entity+action são obrigatórios',
            status_code=422,
        )

    @staticmethod
    async def submit(
        db: AsyncSession,
        *,
        operation_code: str | None = None,
        entity: str | None = None,
        action: str | None = None,
        subject_type: str,
        subject_id: UUID,
        payload: dict[str, Any] | None,
        requested_by: User,
        context: dict[str, Any] | None = None,
        metadata: dict[str, Any] | None = None,
        notes: str | None = None,
        amount: Decimal | float | None = None,
        force_require: bool = False,
        idempotency_key: str | None = None,
    ) -> ApprovalGatewayResult:
        ent, act, op_code = ApprovalGateway.resolve_operation_fields(
            operation_code=operation_code,
            entity=entity,
            action=action,
        )

        if idempotency_key:
            existing = await ApprovalGateway._find_idempotent_request(
                db,
                idempotency_key=idempotency_key,
                requested_by_id=requested_by.id,
            )
            if existing is not None:
                return ApprovalGateway._result_from_request(existing)

        ctx = dict(context or {})
        if amount is not None and 'amount' not in ctx:
            ctx['amount'] = float(amount)

        policy = await PolicyEngine.match_policy(db, op_code, ctx)

        if policy is None:
            if force_require:
                return ApprovalGatewayResult(
                    status=GatewayStatus.DENIED,
                    message=(
                        f'Aprovação obrigatória para {op_code}, '
                        'mas não existe política activa aplicável'
                    ),
                )
            return ApprovalGatewayResult(
                status=GatewayStatus.AUTO_EXECUTED,
                message='Sem política aplicável — execução directa pelo caller',
                entity=ent,
                action=act,
            )

        if not [s for s in policy.steps if s.deleted_at is None]:
            if force_require:
                return ApprovalGatewayResult(
                    status=GatewayStatus.DENIED,
                    message=f'Política {policy.code} sem passos de aprovação configurados',
                )
            return ApprovalGatewayResult(
                status=GatewayStatus.AUTO_EXECUTED,
                message=f'Política {policy.code} sem passos — execução directa',
                entity=ent,
                action=act,
            )

        request = await ApprovalGateway._create_request(
            db,
            policy=policy,
            entity=ent,
            action=act,
            operation_code=op_code,
            subject_type=subject_type,
            subject_id=subject_id,
            payload=payload,
            requested_by=requested_by,
            context=ctx,
            request_metadata=metadata,
            notes=notes,
            amount=Decimal(str(amount)) if amount is not None else None,
            idempotency_key=idempotency_key,
        )
        return ApprovalGatewayResult(
            status=GatewayStatus.PENDING,
            request_id=request.id,
            reference_number=request.reference_number,
            approval_token=request.approval_token,
            entity=request.entity,
            action=request.action,
            lock_version=request.lock_version,
            message=f'Pedido {request.reference_number} aguarda aprovação',
        )

    @staticmethod
    async def _find_idempotent_request(
        db: AsyncSession,
        *,
        idempotency_key: str,
        requested_by_id: UUID,
    ) -> ApprovalRequest | None:
        terminal = {
            ApprovalStatus.REJECTED,
            ApprovalStatus.CANCELLED,
            ApprovalStatus.EXPIRED,
        }
        result = await db.execute(
            select(ApprovalRequest).where(
                ApprovalRequest.idempotency_key == idempotency_key,
                ApprovalRequest.requested_by_id == requested_by_id,
                ApprovalRequest.deleted_at.is_(None),
                ApprovalRequest.status.not_in(list(terminal)),
            )
        )
        return result.scalar_one_or_none()

    @staticmethod
    def _result_from_request(request: ApprovalRequest) -> ApprovalGatewayResult:
        if request.status == ApprovalStatus.EXECUTED:
            status = GatewayStatus.AUTO_EXECUTED
            message = f'Pedido {request.reference_number} já executado (idempotente)'
        else:
            status = GatewayStatus.PENDING
            message = f'Pedido {request.reference_number} já pendente (idempotente)'
        return ApprovalGatewayResult(
            status=status,
            request_id=request.id,
            reference_number=request.reference_number,
            approval_token=request.approval_token,
            entity=request.entity,
            action=request.action,
            lock_version=request.lock_version,
            message=message,
        )

    @staticmethod
    async def _next_reference(db: AsyncSession) -> str:
        from app.core.sequence import allocate_yearly_code

        return await allocate_yearly_code(
            db,
            table='approval_requests',
            column='reference_number',
            code_prefix='APR',
            lock_namespace=25,
        )

    @staticmethod
    def _deadline(minutes: int | None) -> datetime | None:
        if not minutes:
            return None
        return datetime.now(UTC) + timedelta(minutes=minutes)

    @staticmethod
    def _token_expiry(sla_minutes: int | None) -> datetime:
        now = datetime.now(UTC)
        token_deadline = now + timedelta(days=_TOKEN_TTL_DAYS)
        if sla_minutes:
            sla_deadline = now + timedelta(minutes=sla_minutes)
            return max(token_deadline, sla_deadline)
        return token_deadline

    @staticmethod
    async def _create_request(
        db: AsyncSession,
        *,
        policy: ApprovalPolicy,
        entity: str,
        action: str,
        operation_code: str,
        subject_type: str,
        subject_id: UUID,
        payload: dict[str, Any] | None,
        requested_by: User,
        context: dict[str, Any],
        request_metadata: dict[str, Any] | None,
        notes: str | None,
        amount: Decimal | None,
        idempotency_key: str | None,
    ) -> ApprovalRequest:
        reference = await ApprovalGateway._next_reference(db)
        policy_sla = policy.sla_minutes or DEFAULT_SLA_MINUTES
        request = ApprovalRequest(
            reference_number=reference,
            entity=entity,
            action=action,
            operation_code=operation_code,
            request_metadata=request_metadata,
            lock_version=1,
            approval_token=secrets.token_urlsafe(32),
            token_expires_at=ApprovalGateway._token_expiry(policy_sla),
            idempotency_key=idempotency_key,
            policy_id=policy.id,
            subject_type=subject_type,
            subject_id=subject_id,
            status=ApprovalStatus.PENDING,
            mode=policy.mode or ApprovalMode.SEQUENTIAL,
            requested_by_id=requested_by.id,
            payload=payload,
            context_snapshot=context,
            current_step_order=1,
            escalation_level=0,
            sla_deadline_at=ApprovalGateway._deadline(policy_sla),
            notes=notes,
            amount=amount,
        )
        db.add(request)
        await db.flush()

        policy_steps = sorted(
            [s for s in policy.steps if s.deleted_at is None],
            key=lambda s: s.step_order,
        )
        if not policy_steps:
            return request
        step_sla_map: dict[int, int | None] = {
            p.step_order: p.sla_minutes for p in policy_steps
        }
        created_steps: list[ApprovalRequestStep] = []
        for pstep in policy_steps:
            step = ApprovalRequestStep(
                request_id=request.id,
                step_order=pstep.step_order,
                name=pstep.name,
                status=StepStatus.WAITING,
                resolver_type=pstep.resolver_type,
                resolver_value=pstep.resolver_value,
                parallel_group=pstep.parallel_group,
                required_approvals=pstep.required_approvals or 1,
                approval_count=0,
                reassignment_count=0,
                sla_deadline_at=None,
            )
            db.add(step)
            created_steps.append(step)
        await db.flush()

        activate = ApprovalGateway._initial_active_steps(created_steps, policy.mode)
        notify_ids: set[UUID] = set()
        for step in activate:
            await ApprovalGateway._activate_step(
                db,
                step,
                sla_minutes=step_sla_map.get(step.step_order) or policy_sla,
            )
            if step.assignee_user_id:
                notify_ids.add(step.assignee_user_id)
            else:
                assignees = await AssigneeResolver.resolve_assignees(
                    db, step.resolver_type, step.resolver_value
                )
                notify_ids.update(u.id for u in assignees)

        if activate:
            request.current_step_order = min(s.step_order for s in activate)

        await ApprovalGateway._refresh_token_binding(db, request, steps=created_steps)

        await AuditService.log(
            db,
            user_id=requested_by.id,
            action='approval.request',
            entity_name='approval_request',
            entity_id=request.id,
            new_values={
                'reference_number': reference,
                'entity': entity,
                'action': action,
                'operation_code': operation_code,
                'policy_id': str(policy.id),
                'subject_type': subject_type,
                'subject_id': str(subject_id),
                'status': ApprovalStatus.PENDING,
            },
        )
        await NotificationAdapter.notify_event(
            db,
            NotificationEvent.REQUEST_CREATED,
            request,
            notify_ids,
            extra_body=(
                f'Pedido {reference} ({operation_code}) submetido por {requested_by.full_name}'
            ),
        )
        await db.flush()
        return request

    @staticmethod
    def _initial_active_steps(
        steps: list[ApprovalRequestStep],
        mode: str,
    ) -> list[ApprovalRequestStep]:
        if not steps:
            return []
        if mode == ApprovalMode.PARALLEL:
            return list(steps)
        first = min(steps, key=lambda s: s.step_order)
        if first.parallel_group is not None:
            return [s for s in steps if s.parallel_group == first.parallel_group]
        return [first]

    @staticmethod
    async def _activate_step(
        db: AsyncSession,
        step: ApprovalRequestStep,
        *,
        sla_minutes: int,
    ) -> None:
        step.status = StepStatus.PENDING
        step.sla_deadline_at = ApprovalGateway._deadline(sla_minutes)

        base_users = await AssigneeResolver._resolve_base(
            db, step.resolver_type, step.resolver_value
        )
        assignees = await AssigneeResolver.resolve_assignees(
            db, step.resolver_type, step.resolver_value
        )
        if assignees:
            primary = assignees[0]
            base_ids = {u.id for u in base_users}
            if primary.id not in base_ids and base_users:
                step.delegated_from_id = base_users[0].id
            step.assignee_user_id = primary.id
        await db.flush()

    @staticmethod
    async def _refresh_token_binding(
        db: AsyncSession,
        request: ApprovalRequest,
        *,
        steps: list[ApprovalRequestStep] | None = None,
    ) -> None:
        if steps is None:
            result = await db.execute(
                select(ApprovalRequestStep).where(
                    ApprovalRequestStep.request_id == request.id,
                    ApprovalRequestStep.status == StepStatus.PENDING,
                    ApprovalRequestStep.deleted_at.is_(None),
                )
            )
            steps = list(result.scalars().all())
        pending = [s for s in steps if s.status == StepStatus.PENDING and s.deleted_at is None]
        if not pending:
            return
        first = min(pending, key=lambda s: s.step_order)
        if first.assignee_user_id:
            request.token_assignee_id = first.assignee_user_id
            await db.flush()
