"""Domain tenant guard — assert entities belong to the active tenant (Phase 2.5)."""

from __future__ import annotations

from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.real_estate import Client, Contract, Development, Lot, Payment, Receipt, Reservation
from app.platform.domain.entity_registry import ScopeKind, get_scope_spec
from app.platform.tenancy.context import current_tenant_id
from app.platform.tenancy.enforcement import enforce_tenant_match
from app.platform.tenancy.exceptions import TenantScopeViolation


class DomainTenantGuard:
    """Resolve an entity's tenant and enforce match against request context."""

    @classmethod
    async def resolve_entity_tenant_id(
        cls,
        db: AsyncSession,
        *,
        entity_type: str,
        entity_id: UUID,
    ) -> UUID | None:
        """Return owning tenant_id via column or join path. Never writes."""
        spec = get_scope_spec(entity_type)
        if spec is None:
            return None

        if spec.kind == ScopeKind.DIRECT:
            row = await db.get(spec.model, entity_id)
            if row is None:
                return None
            return getattr(row, "tenant_id", None)

        if entity_type == "lot":
            result = await db.execute(
                select(Development.tenant_id)
                .join(Lot, Lot.development_id == Development.id)
                .where(Lot.id == entity_id, Lot.deleted_at.is_(None))
            )
            return result.scalar_one_or_none()

        if entity_type in {"reservation", "contract"}:
            model = Reservation if entity_type == "reservation" else Contract
            result = await db.execute(
                select(Development.tenant_id)
                .select_from(model)
                .join(Lot, model.lot_id == Lot.id)
                .join(Development, Lot.development_id == Development.id)
                .where(model.id == entity_id, model.deleted_at.is_(None))
            )
            return result.scalar_one_or_none()

        if entity_type in {"payment", "receipt"}:
            if entity_type == "payment":
                result = await db.execute(
                    select(Development.tenant_id)
                    .select_from(Payment)
                    .join(Contract, Payment.contract_id == Contract.id)
                    .join(Lot, Contract.lot_id == Lot.id)
                    .join(Development, Lot.development_id == Development.id)
                    .where(Payment.id == entity_id, Payment.deleted_at.is_(None))
                )
            else:
                result = await db.execute(
                    select(Development.tenant_id)
                    .select_from(Receipt)
                    .join(Payment, Receipt.payment_id == Payment.id)
                    .join(Contract, Payment.contract_id == Contract.id)
                    .join(Lot, Contract.lot_id == Lot.id)
                    .join(Development, Lot.development_id == Development.id)
                    .where(Receipt.id == entity_id, Receipt.deleted_at.is_(None))
                )
            return result.scalar_one_or_none()

        return None

    @classmethod
    async def assert_entity_in_tenant(
        cls,
        db: AsyncSession,
        *,
        entity_type: str,
        entity_id: UUID,
        tenant_id: UUID | None = None,
    ) -> UUID:
        """Raise TenantScopeViolation if entity is outside tenant. Returns resolved tenant_id."""
        resolved = await cls.resolve_entity_tenant_id(db, entity_type=entity_type, entity_id=entity_id)
        if resolved is None:
            raise TenantScopeViolation(f"Entity {entity_type}/{entity_id} not found or unscoped")
        ctx = tenant_id if tenant_id is not None else current_tenant_id()
        enforce_tenant_match(resolved, context_tenant_id=ctx, resource_type=entity_type, resource_id=str(entity_id))
        return resolved

    @classmethod
    async def client_belongs_to_tenant(
        cls, db: AsyncSession, client_id: UUID, tenant_id: UUID
    ) -> bool:
        result = await db.execute(
            select(Client.id).where(
                Client.id == client_id,
                Client.tenant_id == tenant_id,
                Client.deleted_at.is_(None),
            )
        )
        return result.scalar_one_or_none() is not None
