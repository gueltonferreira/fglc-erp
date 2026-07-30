"""Protocols for commercial tenant adapters (Phase 2.6 readiness)."""

from __future__ import annotations

from typing import Protocol
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession


class CommercialEntityGuard(Protocol):
    """Assert a commercial entity belongs to a tenant (read-only)."""

    async def assert_in_tenant(
        self,
        db: AsyncSession,
        entity_id: UUID,
        *,
        tenant_id: UUID | None = None,
    ) -> UUID: ...


class CommercialScopedLister(Protocol):
    """List commercial entities scoped to a tenant (read-only)."""

    async def list_for_tenant(
        self,
        db: AsyncSession,
        *,
        tenant_id: UUID | None = None,
        skip: int = 0,
        limit: int = 50,
    ) -> list: ...
