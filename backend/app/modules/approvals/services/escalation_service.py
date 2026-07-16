"""Escalação automática por SLA do Approval Engine."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from uuid import UUID

from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.audit_service import AuditService
from app.models.approvals import (
    ApprovalDecision,
    ApprovalEscalationPath,
    ApprovalPolicy,
    ApprovalRequest,
    ApprovalRequestStep,
)
from app.modules.approvals.constants import (
    DEFAULT_SLA_MINUTES,
    ApprovalStatus,
    NotificationEvent,
    StepStatus,
)
from app.modules.approvals.services.assignee_resolver import AssigneeResolver
from app.modules.approvals.services.gateway import ApprovalGateway
from app.modules.approvals.services.notification_adapter import NotificationAdapter


class EscalationService:
    @staticmethod
    async def process_overdue(db: AsyncSession) -> int:
        """Encontra passos/pedidos past SLA e escala usando o path da política.

        Retorna o número de pedidos escalados.
        """
        now = datetime.now(UTC)
        result = await db.execute(
            select(ApprovalRequest)
            .options(
                selectinload(ApprovalRequest.steps),
                selectinload(ApprovalRequest.policy).selectinload(
                    ApprovalPolicy.escalation_path
                ).selectinload(ApprovalEscalationPath.levels),
            )
            .where(
                ApprovalRequest.deleted_at.is_(None),
                ApprovalRequest.status.in_(
                    [ApprovalStatus.PENDING, ApprovalStatus.ESCALATED]
                ),
                or_(
                    ApprovalRequest.sla_deadline_at < now,
                    ApprovalRequest.id.in_(
                        select(ApprovalRequestStep.request_id).where(
                            ApprovalRequestStep.status == StepStatus.PENDING,
                            ApprovalRequestStep.deleted_at.is_(None),
                            ApprovalRequestStep.sla_deadline_at.is_not(None),
                            ApprovalRequestStep.sla_deadline_at < now,
                        )
                    ),
                ),
            )
        )
        requests = list(result.scalars().unique().all())
        escalated = 0
        for request in requests:
            if await EscalationService._escalate_one(db, request, now=now):
                escalated += 1
        return escalated

    @staticmethod
    async def _escalate_one(
        db: AsyncSession,
        request: ApprovalRequest,
        *,
        now: datetime,
    ) -> bool:
        policy = request.policy
        path = policy.escalation_path if policy else None
        if path is None or not path.is_active or path.deleted_at is not None:
            # Sem path: marcar overdue como escalated sem reassign
            if request.status == ApprovalStatus.PENDING:
                request.status = ApprovalStatus.ESCALATED
                await db.flush()
                await AuditService.log(
                    db,
                    user_id=None,
                    action='approval.escalate',
                    entity_name='approval_request',
                    entity_id=request.id,
                    new_values={
                        'escalation_level': request.escalation_level,
                        'note': 'SLA ultrapassado sem path configurado',
                    },
                )
                return True
            return False

        levels = sorted(
            [lv for lv in path.levels if lv.deleted_at is None],
            key=lambda lv: lv.level_order,
        )
        if not levels:
            return False

        next_index = request.escalation_level  # 0 → first level
        if next_index >= len(levels):
            # Já no último nível — prolonga SLA do último
            level = levels[-1]
        else:
            level = levels[next_index]
            request.escalation_level = next_index + 1

        request.status = ApprovalStatus.ESCALATED
        sla_minutes = level.sla_minutes or (policy.sla_minutes if policy else None) or DEFAULT_SLA_MINUTES
        request.sla_deadline_at = now + timedelta(minutes=sla_minutes)

        pending_steps = [s for s in request.steps if s.status == StepStatus.PENDING]
        notify_ids: set[UUID] = set()
        for step in pending_steps:
            step.resolver_type = level.resolver_type
            step.resolver_value = level.resolver_value
            step.delegated_from_id = None
            await EscalationService._reassign_step(db, step, sla_minutes=sla_minutes)
            if step.assignee_user_id:
                notify_ids.add(step.assignee_user_id)
            else:
                assignees = await AssigneeResolver.resolve_assignees(
                    db, step.resolver_type, step.resolver_value
                )
                notify_ids.update(u.id for u in assignees)

        await ApprovalGateway._refresh_token_binding(db, request, steps=list(request.steps))

        db.add(
            ApprovalDecision(
                request_id=request.id,
                step_id=pending_steps[0].id if pending_steps else None,
                actor_id=request.requested_by_id,
                action='escalate',
                comment=(
                    f'Escalação nível {request.escalation_level}: '
                    f'{level.resolver_type}={level.resolver_value}'
                ),
            )
        )
        await db.flush()
        await AuditService.log(
            db,
            user_id=None,
            action='approval.escalate',
            entity_name='approval_request',
            entity_id=request.id,
            new_values={
                'escalation_level': request.escalation_level,
                'resolver_type': level.resolver_type,
                'resolver_value': level.resolver_value,
                'sla_deadline_at': request.sla_deadline_at.isoformat()
                if request.sla_deadline_at
                else None,
                'reassignment_counts': {
                    str(s.id): s.reassignment_count for s in pending_steps
                },
            },
        )
        await NotificationAdapter.notify_event(
            db,
            NotificationEvent.ESCALATED,
            request,
            notify_ids | {request.requested_by_id},
            extra_body=(
                f'{request.reference_number} escalado para '
                f'{level.resolver_type}:{level.resolver_value}'
            ),
        )
        return True

    @staticmethod
    async def _reassign_step(
        db: AsyncSession,
        step: ApprovalRequestStep,
        *,
        sla_minutes: int,
    ) -> None:
        step.reassignment_count = (step.reassignment_count or 0) + 1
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
            else:
                step.delegated_from_id = None
            step.assignee_user_id = primary.id
        else:
            step.assignee_user_id = None
        await db.flush()
