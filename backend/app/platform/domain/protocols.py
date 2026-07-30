"""Tenant domain integration protocols (Phase 2.5).

Contracts for tenant-aware domain services and repositories.
No commercial table schema changes — join-based scoping where tenant_id is absent.
"""

from __future__ import annotations

from typing import Protocol, TypeVar
from uuid import UUID

from sqlalchemy import Select
from sqlalchemy.ext.asyncio import AsyncSession

T = TypeVar("T")


class TenantResolvable(Protocol):
    """Entity that can be associated with a tenant (directly or via join)."""

    id: UUID


class DomainRepository(Protocol[T]):
    async def get(self, db: AsyncSession, entity_id: UUID) -> T | None: ...

    async def list_for_tenant(
        self,
        db: AsyncSession,
        *,
        tenant_id: UUID,
        skip: int = 0,
        limit: int = 50,
    ) -> list[T]: ...


class TenantScopeStrategy(Protocol):
    """Applies tenant isolation to a SELECT without requiring a column on every table."""

    name: str

    def apply(self, stmt: Select, *, tenant_id: UUID) -> Select: ...

    def model_has_direct_tenant_id(self) -> bool: ...
