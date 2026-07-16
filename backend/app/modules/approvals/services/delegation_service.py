"""Gestão de delegações de aprovação."""

from __future__ import annotations

from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.audit_service import AuditService
from app.models.approvals import ApprovalDelegation
from app.models.user import User
from app.modules.approvals.exceptions import ApprovalError
from app.modules.approvals.schemas import DelegationCreate, DelegationResponse


class DelegationService:
    @staticmethod
    def is_within_window(delegation: ApprovalDelegation, *, now: datetime | None = None) -> bool:
        current = now or datetime.now(UTC)
        starts = delegation.starts_at
        ends = delegation.ends_at
        if starts.tzinfo is None:
            starts = starts.replace(tzinfo=UTC)
        if ends.tzinfo is None:
            ends = ends.replace(tzinfo=UTC)
        if current.tzinfo is None:
            current = current.replace(tzinfo=UTC)
        return starts <= current <= ends

    @staticmethod
    async def get_active_delegate(db: AsyncSession, user_id: UUID) -> User | None:
        result = await db.execute(
            select(ApprovalDelegation)
            .options(selectinload(ApprovalDelegation.to_user))
            .where(
                ApprovalDelegation.from_user_id == user_id,
                ApprovalDelegation.is_active.is_(True),
                ApprovalDelegation.deleted_at.is_(None),
            )
            .order_by(ApprovalDelegation.created_at.desc())
        )
        for delegation in result.scalars().all():
            if not DelegationService.is_within_window(delegation):
                continue
            if delegation.to_user and delegation.to_user.deleted_at is None and delegation.to_user.is_active:
                return delegation.to_user
        return None

    @staticmethod
    async def create(
        db: AsyncSession,
        data: DelegationCreate,
        *,
        actor_id: UUID | None = None,
    ) -> ApprovalDelegation:
        if data.from_user_id == data.to_user_id:
            raise ApprovalError('Não é possível delegar para o próprio utilizador')
        if data.ends_at <= data.starts_at:
            raise ApprovalError('A data de fim deve ser posterior ao início')

        from_user = await db.get(User, data.from_user_id)
        to_user = await db.get(User, data.to_user_id)
        if not from_user or from_user.deleted_at is not None:
            raise ApprovalError('Utilizador de origem não encontrado', status_code=404)
        if not to_user or to_user.deleted_at is not None:
            raise ApprovalError('Utilizador destinatário não encontrado', status_code=404)

        delegation = ApprovalDelegation(
            from_user_id=data.from_user_id,
            to_user_id=data.to_user_id,
            starts_at=data.starts_at,
            ends_at=data.ends_at,
            reason=data.reason,
            is_active=True,
        )
        db.add(delegation)
        await db.flush()
        await AuditService.log(
            db,
            user_id=actor_id,
            action='approval.delegation.create',
            entity_name='approval_delegation',
            entity_id=delegation.id,
            new_values={
                'from_user_id': str(data.from_user_id),
                'to_user_id': str(data.to_user_id),
                'starts_at': data.starts_at.isoformat(),
                'ends_at': data.ends_at.isoformat(),
            },
        )
        await db.refresh(delegation)
        return delegation

    @staticmethod
    async def list_active(db: AsyncSession) -> list[ApprovalDelegation]:
        result = await db.execute(
            select(ApprovalDelegation)
            .options(
                selectinload(ApprovalDelegation.from_user),
                selectinload(ApprovalDelegation.to_user),
            )
            .where(
                ApprovalDelegation.is_active.is_(True),
                ApprovalDelegation.deleted_at.is_(None),
            )
            .order_by(ApprovalDelegation.starts_at.desc())
        )
        now = datetime.now(UTC)
        return [d for d in result.scalars().all() if DelegationService.is_within_window(d, now=now)]

    @staticmethod
    async def deactivate(
        db: AsyncSession,
        delegation_id: UUID,
        *,
        actor_id: UUID | None = None,
    ) -> ApprovalDelegation:
        result = await db.execute(
            select(ApprovalDelegation).where(
                ApprovalDelegation.id == delegation_id,
                ApprovalDelegation.deleted_at.is_(None),
            )
        )
        delegation = result.scalar_one_or_none()
        if not delegation:
            raise ApprovalError('Delegação não encontrada', status_code=404)
        delegation.is_active = False
        await db.flush()
        await AuditService.log(
            db,
            user_id=actor_id,
            action='approval.delegation.deactivate',
            entity_name='approval_delegation',
            entity_id=delegation.id,
            old_values={'is_active': True},
            new_values={'is_active': False},
        )
        return delegation

    @staticmethod
    def to_response(delegation: ApprovalDelegation) -> DelegationResponse:
        return DelegationResponse(
            id=delegation.id,
            from_user_id=delegation.from_user_id,
            to_user_id=delegation.to_user_id,
            starts_at=delegation.starts_at,
            ends_at=delegation.ends_at,
            reason=delegation.reason,
            is_active=delegation.is_active,
            from_user_name=delegation.from_user.full_name if delegation.from_user else None,
            to_user_name=delegation.to_user.full_name if delegation.to_user else None,
            created_at=delegation.created_at,
            updated_at=delegation.updated_at,
        )
