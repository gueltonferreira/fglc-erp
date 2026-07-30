"""Entity association preparation service (Phase 2.4).

Creates *planned* associations between legacy entity IDs and a tenant.
Does not migrate commercial rows, alter passwords, or create GlobalUsers.
"""

from __future__ import annotations

import datetime
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.tenant_entity_association import TenantEntityAssociation

LEGACY_SOURCE_FGLC = "fglc"


class AssociationPrepService:

    @classmethod
    async def plan_association(
        cls,
        db: AsyncSession,
        *,
        entity_type: str,
        entity_id: UUID,
        tenant_id: UUID,
        association_method: str = "manual_plan",
        planned_by: UUID | None = None,
        metadata: dict | None = None,
    ) -> TenantEntityAssociation:
        """Record a planned association. Idempotent on (source, type, id)."""
        existing = await cls.get_association(db, entity_type=entity_type, entity_id=entity_id)
        if existing is not None:
            return existing

        row = TenantEntityAssociation(
            legacy_source=LEGACY_SOURCE_FGLC,
            entity_type=entity_type,
            entity_id=entity_id,
            tenant_id=tenant_id,
            status="planned",
            association_method=association_method,
            planned_by=planned_by,
            association_metadata=metadata,
        )
        db.add(row)
        await db.flush()
        return row

    @classmethod
    async def get_association(
        cls,
        db: AsyncSession,
        *,
        entity_type: str,
        entity_id: UUID,
        legacy_source: str = LEGACY_SOURCE_FGLC,
    ) -> TenantEntityAssociation | None:
        result = await db.execute(
            select(TenantEntityAssociation).where(
                TenantEntityAssociation.legacy_source == legacy_source,
                TenantEntityAssociation.entity_type == entity_type,
                TenantEntityAssociation.entity_id == entity_id,
                TenantEntityAssociation.deleted_at.is_(None),
            )
        )
        return result.scalar_one_or_none()

    @classmethod
    async def verify_association(
        cls, db: AsyncSession, association: TenantEntityAssociation
    ) -> TenantEntityAssociation:
        association.status = "verified"
        association.verified_at = datetime.datetime.now(datetime.UTC)
        await db.flush()
        return association

    @classmethod
    async def list_for_tenant(
        cls, db: AsyncSession, tenant_id: UUID, *, entity_type: str | None = None
    ) -> list[TenantEntityAssociation]:
        q = select(TenantEntityAssociation).where(
            TenantEntityAssociation.tenant_id == tenant_id,
            TenantEntityAssociation.deleted_at.is_(None),
        )
        if entity_type:
            q = q.where(TenantEntityAssociation.entity_type == entity_type)
        result = await db.execute(q.order_by(TenantEntityAssociation.created_at.desc()))
        return list(result.scalars().all())

    @classmethod
    async def count_by_status(cls, db: AsyncSession, tenant_id: UUID) -> dict[str, int]:
        rows = await cls.list_for_tenant(db, tenant_id)
        counts: dict[str, int] = {"planned": 0, "verified": 0, "superseded": 0}
        for row in rows:
            counts[row.status] = counts.get(row.status, 0) + 1
        return counts
