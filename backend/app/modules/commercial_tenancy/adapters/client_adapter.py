"""Clients commercial adapter — direct tenant_id."""

from __future__ import annotations

from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.commercial_tenancy.adapters.base import CommercialAdapterBase
from app.modules.domain_tenancy.services.domain_services import ClientDomainService
from app.platform.domain.guard import DomainTenantGuard


class ClientCommercialAdapter(CommercialAdapterBase):
    module = "clients"
    entity_types = ("client",)
    legacy_service_import = "app.services.client_service.ClientService"
    backfill_required = False

    @classmethod
    async def assert_client_in_tenant(
        cls, db: AsyncSession, client_id: UUID, *, tenant_id: UUID | None = None
    ) -> UUID:
        return await cls.assert_entity(
            db, entity_type="client", entity_id=client_id, tenant_id=tenant_id
        )

    @classmethod
    async def client_belongs_to_tenant(
        cls, db: AsyncSession, client_id: UUID, tenant_id: UUID
    ) -> bool:
        return await DomainTenantGuard.client_belongs_to_tenant(db, client_id, tenant_id)

    @classmethod
    async def list_clients(
        cls, db: AsyncSession, *, tenant_id: UUID | None = None, skip: int = 0, limit: int = 50
    ):
        return await ClientDomainService.list(db, tenant_id=tenant_id, skip=skip, limit=limit)
