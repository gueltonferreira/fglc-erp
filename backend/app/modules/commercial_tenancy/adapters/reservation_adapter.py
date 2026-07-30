"""Reservation commercial adapter."""

from __future__ import annotations

from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.commercial_tenancy.adapters.base import CommercialAdapterBase
from app.modules.domain_tenancy.services.domain_services import ReservationDomainService


class ReservationCommercialAdapter(CommercialAdapterBase):
    module = "reservations"
    entity_types = ("reservation",)
    legacy_service_import = "app.modules.reservations.services.reservation_service.ReservationService"
    backfill_required = True

    @classmethod
    async def assert_reservation_in_tenant(
        cls, db: AsyncSession, reservation_id: UUID, *, tenant_id: UUID | None = None
    ) -> UUID:
        return await cls.assert_entity(
            db, entity_type="reservation", entity_id=reservation_id, tenant_id=tenant_id
        )

    @classmethod
    async def list_reservations(
        cls, db: AsyncSession, *, tenant_id: UUID | None = None, skip: int = 0, limit: int = 50
    ):
        return await ReservationDomainService.list(db, tenant_id=tenant_id, skip=skip, limit=limit)
