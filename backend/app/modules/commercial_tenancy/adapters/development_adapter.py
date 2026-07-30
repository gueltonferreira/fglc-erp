"""Developments commercial adapter — direct tenant_id."""

from __future__ import annotations

from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.commercial_tenancy.adapters.base import CommercialAdapterBase
from app.modules.domain_tenancy.services.domain_services import DevelopmentDomainService


class DevelopmentCommercialAdapter(CommercialAdapterBase):
    module = "developments"
    entity_types = ("development",)
    legacy_service_import = "app.services.development_service.DevelopmentService"
    backfill_required = False

    @classmethod
    async def assert_development_in_tenant(
        cls, db: AsyncSession, development_id: UUID, *, tenant_id: UUID | None = None
    ) -> UUID:
        return await cls.assert_entity(
            db, entity_type="development", entity_id=development_id, tenant_id=tenant_id
        )

    @classmethod
    async def list_developments(
        cls, db: AsyncSession, *, tenant_id: UUID | None = None, skip: int = 0, limit: int = 50
    ):
        return await DevelopmentDomainService.list(db, tenant_id=tenant_id, skip=skip, limit=limit)

    @classmethod
    async def get_development(
        cls, db: AsyncSession, development_id: UUID, *, tenant_id: UUID | None = None
    ):
        return await DevelopmentDomainService.get(db, development_id, tenant_id=tenant_id)
