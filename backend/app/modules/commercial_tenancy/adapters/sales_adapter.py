"""Sales commercial adapter — contracts/payments via domain join strategies."""

from __future__ import annotations

from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.commercial_tenancy.adapters.base import CommercialAdapterBase
from app.modules.domain_tenancy.services.domain_services import (
    ContractDomainService,
    PaymentDomainService,
)


class SalesCommercialAdapter(CommercialAdapterBase):
    module = "sales"
    entity_types = ("contract", "payment")
    legacy_service_import = "app.modules.sales.services.sale_service.SaleService"
    backfill_required = True

    @classmethod
    async def assert_contract_in_tenant(
        cls, db: AsyncSession, contract_id: UUID, *, tenant_id: UUID | None = None
    ) -> UUID:
        return await cls.assert_entity(
            db, entity_type="contract", entity_id=contract_id, tenant_id=tenant_id
        )

    @classmethod
    async def assert_payment_in_tenant(
        cls, db: AsyncSession, payment_id: UUID, *, tenant_id: UUID | None = None
    ) -> UUID:
        return await cls.assert_entity(
            db, entity_type="payment", entity_id=payment_id, tenant_id=tenant_id
        )

    @classmethod
    async def list_contracts(
        cls, db: AsyncSession, *, tenant_id: UUID | None = None, skip: int = 0, limit: int = 50
    ):
        return await ContractDomainService.list(db, tenant_id=tenant_id, skip=skip, limit=limit)

    @classmethod
    async def list_payments(
        cls, db: AsyncSession, *, tenant_id: UUID | None = None, skip: int = 0, limit: int = 50
    ):
        return await PaymentDomainService.list(db, tenant_id=tenant_id, skip=skip, limit=limit)
