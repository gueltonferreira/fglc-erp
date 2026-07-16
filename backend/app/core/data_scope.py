"""Row-level data scoping for Role-Based Access Control.

Commercial users may only read records they own or created.
Directors / managers / admin / finance may see company-wide commercial or
financial aggregates according to their role.
"""

from __future__ import annotations

from typing import Protocol
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import or_, select, union_all
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.sql import Select

from app.core.permissions import RoleCode
from app.models.crm import Lead
from app.models.real_estate import AuditLog, Contract, Reservation
from app.models.workflow import WorkflowInstance


class _ScopedAuth(Protocol):
    role_code: str | None

    class _User(Protocol):
        id: UUID
        is_superuser: bool

    user: _User


# Roles that are restricted to their own commercial portfolio.
OWN_DATA_ROLES: frozenset[str] = frozenset({RoleCode.COMERCIAL.value})

# Roles allowed to see company-wide financial KPIs (finance dashboard, company totals).
COMPANY_FINANCE_ROLES: frozenset[str] = frozenset(
    {
        RoleCode.ADMINISTRADOR.value,
        RoleCode.DIRETOR.value,
        RoleCode.GERENTE.value,
        RoleCode.FINANCEIRO.value,
        RoleCode.CAIXA.value,
    }
)

# Roles allowed to see company-wide commercial portfolios (all sellers).
COMPANY_COMMERCIAL_ROLES: frozenset[str] = frozenset(
    {
        RoleCode.ADMINISTRADOR.value,
        RoleCode.DIRETOR.value,
        RoleCode.GERENTE.value,
    }
)


def is_own_data_scoped(auth: _ScopedAuth) -> bool:
    if auth.user.is_superuser:
        return False
    return (auth.role_code or '') in OWN_DATA_ROLES


def can_view_company_finance(auth: _ScopedAuth) -> bool:
    if auth.user.is_superuser:
        return True
    return (auth.role_code or '') in COMPANY_FINANCE_ROLES


def can_view_company_commercial(auth: _ScopedAuth) -> bool:
    if auth.user.is_superuser:
        return True
    return (auth.role_code or '') in COMPANY_COMMERCIAL_ROLES


def assert_company_finance_access(auth: _ScopedAuth) -> None:
    if not can_view_company_finance(auth):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail='Acesso a indicadores financeiros da empresa não autorizado',
        )


def forbid_foreign_record(detail: str = 'Acesso não autorizado a este registo') -> None:
    raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=detail)


def owned_client_ids_query(user_id: UUID) -> Select:
    """Client IDs attributable to a commercial user (Client has no owner_id column)."""
    from_contracts = select(Contract.client_id.label('client_id')).where(
        Contract.seller_id == user_id,
        Contract.deleted_at.is_(None),
        Contract.client_id.is_not(None),
    )
    from_reservations = select(Reservation.client_id.label('client_id')).where(
        Reservation.seller_id == user_id,
        Reservation.deleted_at.is_(None),
        Reservation.client_id.is_not(None),
    )
    from_leads = select(Lead.client_id.label('client_id')).where(
        Lead.owner_id == user_id,
        Lead.deleted_at.is_(None),
        Lead.client_id.is_not(None),
    )
    from_workflows = select(WorkflowInstance.client_id.label('client_id')).where(
        or_(
            WorkflowInstance.owner_id == user_id,
            WorkflowInstance.started_by_id == user_id,
        ),
        WorkflowInstance.deleted_at.is_(None),
        WorkflowInstance.client_id.is_not(None),
    )
    from_audit = select(AuditLog.entity_id.label('client_id')).where(
        AuditLog.action == 'client.create',
        AuditLog.entity_name == 'client',
        AuditLog.user_id == user_id,
        AuditLog.entity_id.is_not(None),
    )
    return union_all(from_contracts, from_reservations, from_leads, from_workflows, from_audit)


async def user_owns_client(db: AsyncSession, user_id: UUID, client_id: UUID) -> bool:
    owned = owned_client_ids_query(user_id).subquery()
    result = await db.execute(select(1).where(owned.c.client_id == client_id).limit(1))
    return result.scalar_one_or_none() is not None


def workflow_owned_by(user_id: UUID):
    return or_(
        WorkflowInstance.owner_id == user_id,
        WorkflowInstance.started_by_id == user_id,
    )
