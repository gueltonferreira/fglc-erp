"""Resolução de aprovadores e aplicação de delegações activas."""

from __future__ import annotations

from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.approvals import ApprovalDelegation
from app.models.rbac import Role, RolePermission
from app.models.real_estate import Permission
from app.models.user import User
from app.modules.approvals.constants import ResolverType
from app.modules.approvals.services.delegation_service import DelegationService


class AssigneeResolver:
    @staticmethod
    async def resolve_assignees(
        db: AsyncSession,
        resolver_type: str,
        resolver_value: str,
    ) -> list[User]:
        users = await AssigneeResolver._resolve_base(db, resolver_type, resolver_value)
        redirected: list[User] = []
        seen: set[UUID] = set()
        for user in users:
            if not user.is_active or user.deleted_at is not None:
                continue
            target = await AssignmentRedirect.apply_delegation(db, user)
            if target.id in seen:
                continue
            seen.add(target.id)
            redirected.append(target)
        return redirected

    @staticmethod
    async def _resolve_base(
        db: AsyncSession,
        resolver_type: str,
        resolver_value: str,
    ) -> list[User]:
        rtype = (resolver_type or '').strip().lower()
        value = (resolver_value or '').strip()
        if not value:
            return []

        if rtype == ResolverType.USER:
            try:
                user_id = UUID(value)
            except ValueError:
                return []
            user = await db.get(User, user_id)
            return [user] if user and user.deleted_at is None else []

        if rtype == ResolverType.ROLE:
            result = await db.execute(
                select(User)
                .join(Role, Role.id == User.role_id)
                .where(
                    Role.code == value,
                    Role.deleted_at.is_(None),
                    Role.is_active.is_(True),
                    User.is_active.is_(True),
                    User.deleted_at.is_(None),
                )
            )
            return list(result.scalars().unique().all())

        if rtype == ResolverType.DEPARTMENT:
            result = await db.execute(
                select(User).where(
                    User.department == value,
                    User.is_active.is_(True),
                    User.deleted_at.is_(None),
                )
            )
            return list(result.scalars().unique().all())

        if rtype == ResolverType.PERMISSION:
            result = await db.execute(
                select(User)
                .join(Role, Role.id == User.role_id)
                .join(RolePermission, RolePermission.role_id == Role.id)
                .join(Permission, Permission.id == RolePermission.permission_id)
                .where(
                    Permission.code == value,
                    Permission.is_active.is_(True),
                    Permission.deleted_at.is_(None),
                    RolePermission.deleted_at.is_(None),
                    Role.is_active.is_(True),
                    Role.deleted_at.is_(None),
                    User.is_active.is_(True),
                    User.deleted_at.is_(None),
                )
            )
            return list(result.scalars().unique().all())

        return []

    @staticmethod
    async def user_matches_resolver(
        db: AsyncSession,
        user: User,
        resolver_type: str,
        resolver_value: str,
        *,
        account_delegation: bool = True,
    ) -> bool:
        """True se o utilizador (ou o delegante activo) encaixa no resolver."""
        candidates = await AssigneeResolver._resolve_base(db, resolver_type, resolver_value)
        candidate_ids = {u.id for u in candidates}
        if user.id in candidate_ids:
            return True
        if not account_delegation:
            return False
        # O actor é delegatee de alguém que encaixa no resolver
        now_delegations = await db.execute(
            select(ApprovalDelegation).where(
                ApprovalDelegation.to_user_id == user.id,
                ApprovalDelegation.is_active.is_(True),
                ApprovalDelegation.deleted_at.is_(None),
            )
        )
        for delegation in now_delegations.scalars().all():
            if not DelegationService.is_within_window(delegation):
                continue
            if delegation.from_user_id in candidate_ids:
                return True
        return False


class AssignmentRedirect:
    @staticmethod
    async def apply_delegation(db: AsyncSession, user: User) -> User:
        delegate = await DelegationService.get_active_delegate(db, user.id)
        if delegate is None:
            return user
        loaded = (
            await db.execute(
                select(User)
                .options(selectinload(User.role))
                .where(User.id == delegate.id, User.deleted_at.is_(None))
            )
        ).scalar_one_or_none()
        return loaded or delegate
