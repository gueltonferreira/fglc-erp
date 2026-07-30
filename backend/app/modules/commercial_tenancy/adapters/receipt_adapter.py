"""Receipt commercial adapter."""

from __future__ import annotations

from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.commercial_tenancy.adapters.base import CommercialAdapterBase
from app.modules.domain_tenancy.services.domain_services import ReceiptDomainService


class ReceiptCommercialAdapter(CommercialAdapterBase):
    module = "receipts"
    entity_types = ("receipt",)
    legacy_service_import = "app.modules.receipts.services.receipt_service.ReceiptService"
    backfill_required = True

    @classmethod
    async def assert_receipt_in_tenant(
        cls, db: AsyncSession, receipt_id: UUID, *, tenant_id: UUID | None = None
    ) -> UUID:
        return await cls.assert_entity(
            db, entity_type="receipt", entity_id=receipt_id, tenant_id=tenant_id
        )

    @classmethod
    async def list_receipts(
        cls, db: AsyncSession, *, tenant_id: UUID | None = None, skip: int = 0, limit: int = 50
    ):
        return await ReceiptDomainService.list(db, tenant_id=tenant_id, skip=skip, limit=limit)
