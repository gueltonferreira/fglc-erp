"""Prepared tenant-aware domain services (Phase 2.5).

These services demonstrate and provide tenant-scoped access patterns for
commercial entities. They do **not** replace existing FGLC routers/services
and do **not** alter operational tables.
"""

from __future__ import annotations

from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.models.real_estate import Client, Contract, Development, Lot, Payment, Receipt, Reservation
from app.platform.domain.guard import DomainTenantGuard
from app.platform.domain.repository import TenantAwareRepository
from app.platform.domain.query import TenantAwareQuery


class DevelopmentDomainService:
    """Tenant-scoped developments (direct tenant_id)."""

    repo = TenantAwareRepository("development", Development)

    @classmethod
    async def list(cls, db: AsyncSession, *, tenant_id: UUID | None = None, skip: int = 0, limit: int = 50):
        return await cls.repo.list_for_tenant(db, tenant_id=tenant_id, skip=skip, limit=limit)

    @classmethod
    async def get(cls, db: AsyncSession, development_id: UUID, *, tenant_id: UUID | None = None):
        return await cls.repo.get(db, development_id, tenant_id=tenant_id)


class ClientDomainService:
    """Tenant-scoped clients (direct tenant_id)."""

    repo = TenantAwareRepository("client", Client)

    @classmethod
    async def list(cls, db: AsyncSession, *, tenant_id: UUID | None = None, skip: int = 0, limit: int = 50):
        return await cls.repo.list_for_tenant(db, tenant_id=tenant_id, skip=skip, limit=limit)

    @classmethod
    async def get(cls, db: AsyncSession, client_id: UUID, *, tenant_id: UUID | None = None):
        return await cls.repo.get(db, client_id, tenant_id=tenant_id)


class LotDomainService:
    """Lots scoped via development.tenant_id (no lots.tenant_id column)."""

    repo = TenantAwareRepository("lot", Lot)

    @classmethod
    async def list(cls, db: AsyncSession, *, tenant_id: UUID | None = None, skip: int = 0, limit: int = 50):
        return await cls.repo.list_for_tenant(db, tenant_id=tenant_id, skip=skip, limit=limit)

    @classmethod
    async def get(cls, db: AsyncSession, lot_id: UUID, *, tenant_id: UUID | None = None):
        return await cls.repo.get(db, lot_id, tenant_id=tenant_id)

    @classmethod
    async def assert_in_tenant(cls, db: AsyncSession, lot_id: UUID, *, tenant_id: UUID | None = None) -> UUID:
        return await DomainTenantGuard.assert_entity_in_tenant(
            db, entity_type="lot", entity_id=lot_id, tenant_id=tenant_id
        )


class ContractDomainService:
    """Contracts scoped via lot → development (no contracts.tenant_id)."""

    repo = TenantAwareRepository("contract", Contract)

    @classmethod
    async def list(cls, db: AsyncSession, *, tenant_id: UUID | None = None, skip: int = 0, limit: int = 50):
        return await cls.repo.list_for_tenant(db, tenant_id=tenant_id, skip=skip, limit=limit)

    @classmethod
    async def get(cls, db: AsyncSession, contract_id: UUID, *, tenant_id: UUID | None = None):
        return await cls.repo.get(db, contract_id, tenant_id=tenant_id)


class ReservationDomainService:
    repo = TenantAwareRepository("reservation", Reservation)

    @classmethod
    async def list(cls, db: AsyncSession, *, tenant_id: UUID | None = None, skip: int = 0, limit: int = 50):
        return await cls.repo.list_for_tenant(db, tenant_id=tenant_id, skip=skip, limit=limit)

    @classmethod
    async def get(cls, db: AsyncSession, reservation_id: UUID, *, tenant_id: UUID | None = None):
        return await cls.repo.get(db, reservation_id, tenant_id=tenant_id)


class PaymentDomainService:
    repo = TenantAwareRepository("payment", Payment)

    @classmethod
    async def list(cls, db: AsyncSession, *, tenant_id: UUID | None = None, skip: int = 0, limit: int = 50):
        return await cls.repo.list_for_tenant(db, tenant_id=tenant_id, skip=skip, limit=limit)


class ReceiptDomainService:
    repo = TenantAwareRepository("receipt", Receipt)

    @classmethod
    async def list(cls, db: AsyncSession, *, tenant_id: UUID | None = None, skip: int = 0, limit: int = 50):
        return await cls.repo.list_for_tenant(db, tenant_id=tenant_id, skip=skip, limit=limit)


class DomainScopeCatalog:
    """Expose registry metadata for platform tooling / docs."""

    @staticmethod
    def catalog() -> list[dict]:
        from app.platform.domain.entity_registry import list_scope_specs

        return list_scope_specs()

    @staticmethod
    def strategy_for(entity_type: str) -> str | None:
        return TenantAwareQuery.strategy_kind(entity_type)
