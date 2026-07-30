"""Tenant-aware repository base (Phase 2.5).

Optional base for new domain services. Existing commercial services remain
untouched for FGLC compatibility.
"""

from __future__ import annotations

from typing import Generic, TypeVar
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import DeclarativeBase

from app.platform.domain.query import TenantAwareQuery

T = TypeVar("T", bound=DeclarativeBase)


class TenantAwareRepository(Generic[T]):
    """Generic repository that always lists/gets within a tenant scope strategy."""

    entity_type: str
    model: type[T]

    def __init__(self, entity_type: str, model: type[T]):
        self.entity_type = entity_type
        self.model = model

    async def get(
        self,
        db: AsyncSession,
        entity_id: UUID,
        *,
        tenant_id: UUID | None = None,
    ) -> T | None:
        stmt = TenantAwareQuery.select_entity(
            self.model, entity_type=self.entity_type, tenant_id=tenant_id
        ).where(self.model.id == entity_id)  # type: ignore[attr-defined]
        if hasattr(self.model, "deleted_at"):
            stmt = stmt.where(self.model.deleted_at.is_(None))  # type: ignore[attr-defined]
        result = await db.execute(stmt)
        return result.scalars().first()

    async def list_for_tenant(
        self,
        db: AsyncSession,
        *,
        tenant_id: UUID | None = None,
        skip: int = 0,
        limit: int = 50,
    ) -> list[T]:
        stmt = TenantAwareQuery.select_entity(
            self.model, entity_type=self.entity_type, tenant_id=tenant_id
        )
        if hasattr(self.model, "deleted_at"):
            stmt = stmt.where(self.model.deleted_at.is_(None))  # type: ignore[attr-defined]
        stmt = stmt.offset(skip).limit(limit)
        result = await db.execute(stmt)
        return list(result.scalars().unique().all())

    async def count_for_tenant(
        self,
        db: AsyncSession,
        *,
        tenant_id: UUID | None = None,
    ) -> int:
        base = TenantAwareQuery.select_entity(
            self.model, entity_type=self.entity_type, tenant_id=tenant_id
        )
        if hasattr(self.model, "deleted_at"):
            base = base.where(self.model.deleted_at.is_(None))  # type: ignore[attr-defined]
        # Count distinct primary keys after joins
        count_stmt = select(func.count()).select_from(base.subquery())
        result = await db.execute(count_stmt)
        return int(result.scalar_one())
