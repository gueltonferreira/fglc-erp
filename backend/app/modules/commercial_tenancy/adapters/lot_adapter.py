"""Lots commercial adapter — scoped via development."""

from __future__ import annotations

from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.commercial_tenancy.adapters.base import CommercialAdapterBase
from app.modules.domain_tenancy.services.domain_services import LotDomainService


class LotCommercialAdapter(CommercialAdapterBase):
    module = "lots"
    entity_types = ("lot",)
    legacy_service_import = "app.services.lot_service.LotService"
    backfill_required = True

    @classmethod
    async def assert_lot_in_tenant(
        cls, db: AsyncSession, lot_id: UUID, *, tenant_id: UUID | None = None
    ) -> UUID:
        return await LotDomainService.assert_in_tenant(db, lot_id, tenant_id=tenant_id)

    @classmethod
    async def list_lots(
        cls, db: AsyncSession, *, tenant_id: UUID | None = None, skip: int = 0, limit: int = 50
    ):
        return await LotDomainService.list(db, tenant_id=tenant_id, skip=skip, limit=limit)
