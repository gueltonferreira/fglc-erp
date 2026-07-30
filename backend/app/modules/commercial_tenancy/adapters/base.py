"""Shared helpers for commercial adapters (Phase 2.6)."""

from __future__ import annotations

from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.core import tenant_flags
from app.platform.domain.guard import DomainTenantGuard


class CommercialAdapterBase:
    """Base for readiness adapters.

    Methods are safe to call from tests/tooling. Production commercial routers
    must not call these until ``commercial_tenancy_wiring_enabled()`` is True
    (Phase 2.6 keeps wiring permanently off).
    """

    module: str = "unknown"
    entity_types: tuple[str, ...] = ()
    legacy_service_import: str = ""
    backfill_required: bool = False

    @classmethod
    def wiring_active(cls) -> bool:
        return tenant_flags.commercial_tenancy_wiring_enabled()

    @classmethod
    def readiness_metadata(cls) -> dict:
        return {
            "module": cls.module,
            "entity_types": list(cls.entity_types),
            "legacy_service": cls.legacy_service_import,
            "adapter_ready": True,
            "wired_to_routers": cls.wiring_active(),
            "backfill_required": cls.backfill_required,
            "backfill_executed": False,
            "mutates_commercial_data": False,
        }

    @classmethod
    async def assert_entity(
        cls,
        db: AsyncSession,
        *,
        entity_type: str,
        entity_id: UUID,
        tenant_id: UUID | None = None,
    ) -> UUID:
        return await DomainTenantGuard.assert_entity_in_tenant(
            db, entity_type=entity_type, entity_id=entity_id, tenant_id=tenant_id
        )

    @classmethod
    async def resolve_entity_tenant(
        cls,
        db: AsyncSession,
        *,
        entity_type: str,
        entity_id: UUID,
    ) -> UUID | None:
        return await DomainTenantGuard.resolve_entity_tenant_id(
            db, entity_type=entity_type, entity_id=entity_id
        )
