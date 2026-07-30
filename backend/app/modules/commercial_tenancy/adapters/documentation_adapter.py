"""Documentation commercial adapter — scopes via contract → lot → development."""

from __future__ import annotations

from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.commercial_tenancy.adapters.base import CommercialAdapterBase


class DocumentationCommercialAdapter(CommercialAdapterBase):
    module = "documentation"
    entity_types = ("contract",)
    legacy_service_import = (
        "app.modules.documentation.services.documentation_service.SaleDocumentationService"
    )
    backfill_required = True

    @classmethod
    async def assert_contract_in_tenant(
        cls, db: AsyncSession, contract_id: UUID, *, tenant_id: UUID | None = None
    ) -> UUID:
        return await cls.assert_entity(
            db, entity_type="contract", entity_id=contract_id, tenant_id=tenant_id
        )
