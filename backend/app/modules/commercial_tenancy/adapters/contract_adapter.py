"""Contracts commercial adapter."""

from __future__ import annotations

from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.commercial_tenancy.adapters.base import CommercialAdapterBase
from app.modules.domain_tenancy.services.domain_services import ContractDomainService


class ContractCommercialAdapter(CommercialAdapterBase):
    module = "contracts"
    entity_types = ("contract",)
    legacy_service_import = "app.modules.sales.services.contract_service.ContractService"
    backfill_required = True

    @classmethod
    async def assert_contract_in_tenant(
        cls, db: AsyncSession, contract_id: UUID, *, tenant_id: UUID | None = None
    ) -> UUID:
        return await cls.assert_entity(
            db, entity_type="contract", entity_id=contract_id, tenant_id=tenant_id
        )

    @classmethod
    async def list_contracts(
        cls, db: AsyncSession, *, tenant_id: UUID | None = None, skip: int = 0, limit: int = 50
    ):
        return await ContractDomainService.list(db, tenant_id=tenant_id, skip=skip, limit=limit)

    @classmethod
    async def get_contract(
        cls, db: AsyncSession, contract_id: UUID, *, tenant_id: UUID | None = None
    ):
        return await ContractDomainService.get(db, contract_id, tenant_id=tenant_id)
