"""Entity → tenant scope strategy registry (Phase 2.5).

Documents how each commercial entity resolves tenant_id:
- direct column when present
- parent joins when column is missing (no backfill / no schema change)

This registry is read-only metadata + query builders. It never migrates data.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from typing import Callable
from uuid import UUID

from sqlalchemy import Select, select
from sqlalchemy.orm import DeclarativeBase

from app.models.real_estate import Client, Contract, Development, Lot, Payment, Receipt, Reservation
from app.models.user import User
from app.models.company import CompanySettings
from app.models.finance_task import FinanceTask
from app.models.notification import Notification
from app.models.development_obligation import DevelopmentFinancialObligation
from app.models.settlement import SettlementObligation


class ScopeKind(StrEnum):
    DIRECT = "direct"  # model.tenant_id
    VIA_DEVELOPMENT = "via_development"  # lot → development.tenant_id
    VIA_LOT_DEVELOPMENT = "via_lot_development"  # reservation/contract → lot → development
    VIA_CONTRACT_LOT = "via_contract_lot"  # payment → contract → lot → development
    VIA_PAYMENT_CONTRACT = "via_payment_contract"  # receipt → payment → contract → lot → development
    VIA_CLIENT = "via_client"  # entity.client_id → clients.tenant_id
    UNSCOPED = "unscoped"  # no path yet — future backfill


@dataclass(frozen=True, slots=True)
class EntityScopeSpec:
    entity_type: str
    model: type[DeclarativeBase]
    kind: ScopeKind
    notes: str = ""
    backfill_required: bool = False


def _direct_filter(model: type, stmt: Select, tenant_id: UUID) -> Select:
    return stmt.where(model.tenant_id == tenant_id)  # type: ignore[attr-defined]


def apply_lot_via_development(stmt: Select, *, tenant_id: UUID) -> Select:
    """Scope lots by joining developments (lots have no tenant_id column)."""
    return (
        stmt.join(Development, Lot.development_id == Development.id).where(
            Development.tenant_id == tenant_id,
            Development.deleted_at.is_(None),
        )
    )


def apply_via_lot_development(
    stmt: Select,
    *,
    tenant_id: UUID,
    lot_id_column,
) -> Select:
    return (
        stmt.join(Lot, lot_id_column == Lot.id)
        .join(Development, Lot.development_id == Development.id)
        .where(
            Development.tenant_id == tenant_id,
            Development.deleted_at.is_(None),
            Lot.deleted_at.is_(None),
        )
    )


def apply_via_contract_lot(stmt: Select, *, tenant_id: UUID, contract_id_column) -> Select:
    return (
        stmt.join(Contract, contract_id_column == Contract.id)
        .join(Lot, Contract.lot_id == Lot.id)
        .join(Development, Lot.development_id == Development.id)
        .where(
            Development.tenant_id == tenant_id,
            Development.deleted_at.is_(None),
            Lot.deleted_at.is_(None),
            Contract.deleted_at.is_(None),
        )
    )


def apply_via_payment_contract(stmt: Select, *, tenant_id: UUID, payment_id_column) -> Select:
    return (
        stmt.join(Payment, payment_id_column == Payment.id)
        .join(Contract, Payment.contract_id == Contract.id)
        .join(Lot, Contract.lot_id == Lot.id)
        .join(Development, Lot.development_id == Development.id)
        .where(
            Development.tenant_id == tenant_id,
            Development.deleted_at.is_(None),
            Lot.deleted_at.is_(None),
            Contract.deleted_at.is_(None),
            Payment.deleted_at.is_(None),
        )
    )


ENTITY_SCOPE_REGISTRY: dict[str, EntityScopeSpec] = {
    "user": EntityScopeSpec("user", User, ScopeKind.DIRECT),
    "company_settings": EntityScopeSpec("company_settings", CompanySettings, ScopeKind.DIRECT),
    "development": EntityScopeSpec("development", Development, ScopeKind.DIRECT),
    "client": EntityScopeSpec("client", Client, ScopeKind.DIRECT),
    "finance_task": EntityScopeSpec("finance_task", FinanceTask, ScopeKind.DIRECT),
    "notification": EntityScopeSpec("notification", Notification, ScopeKind.DIRECT),
    "development_obligation": EntityScopeSpec(
        "development_obligation", DevelopmentFinancialObligation, ScopeKind.DIRECT
    ),
    "settlement": EntityScopeSpec("settlement", SettlementObligation, ScopeKind.DIRECT),
    "lot": EntityScopeSpec(
        "lot",
        Lot,
        ScopeKind.VIA_DEVELOPMENT,
        notes="Join developments.tenant_id — no lots.tenant_id yet",
        backfill_required=True,
    ),
    "reservation": EntityScopeSpec(
        "reservation",
        Reservation,
        ScopeKind.VIA_LOT_DEVELOPMENT,
        notes="Join lot → development",
        backfill_required=True,
    ),
    "contract": EntityScopeSpec(
        "contract",
        Contract,
        ScopeKind.VIA_LOT_DEVELOPMENT,
        notes="Join lot → development (client.tenant_id also available)",
        backfill_required=True,
    ),
    "payment": EntityScopeSpec(
        "payment",
        Payment,
        ScopeKind.VIA_CONTRACT_LOT,
        notes="Join contract → lot → development",
        backfill_required=True,
    ),
    "receipt": EntityScopeSpec(
        "receipt",
        Receipt,
        ScopeKind.VIA_PAYMENT_CONTRACT,
        notes="Join payment → contract → lot → development",
        backfill_required=True,
    ),
}


def get_scope_spec(entity_type: str) -> EntityScopeSpec | None:
    return ENTITY_SCOPE_REGISTRY.get(entity_type)


def list_scope_specs() -> list[dict]:
    return [
        {
            "entity_type": s.entity_type,
            "table": s.model.__tablename__,  # type: ignore[attr-defined]
            "kind": s.kind.value,
            "notes": s.notes,
            "backfill_required": s.backfill_required,
            "direct_tenant_id": s.kind == ScopeKind.DIRECT,
        }
        for s in ENTITY_SCOPE_REGISTRY.values()
    ]


ScopeApplier = Callable[[Select, UUID], Select]


def scope_applier_for(entity_type: str) -> ScopeApplier | None:
    """Return a function ``(stmt, tenant_id) -> stmt`` for the entity type."""
    spec = get_scope_spec(entity_type)
    if spec is None:
        return None

    if spec.kind == ScopeKind.DIRECT:
        model = spec.model

        def _direct(stmt: Select, tenant_id: UUID) -> Select:
            return _direct_filter(model, stmt, tenant_id)

        return _direct

    if spec.kind == ScopeKind.VIA_DEVELOPMENT:

        def _lot(stmt: Select, tenant_id: UUID) -> Select:
            return apply_lot_via_development(stmt, tenant_id=tenant_id)

        return _lot

    if spec.kind == ScopeKind.VIA_LOT_DEVELOPMENT:
        model = spec.model

        def _via_lot(stmt: Select, tenant_id: UUID) -> Select:
            return apply_via_lot_development(stmt, tenant_id=tenant_id, lot_id_column=model.lot_id)  # type: ignore[attr-defined]

        return _via_lot

    if spec.kind == ScopeKind.VIA_CONTRACT_LOT:
        model = spec.model

        def _via_contract(stmt: Select, tenant_id: UUID) -> Select:
            return apply_via_contract_lot(
                stmt, tenant_id=tenant_id, contract_id_column=model.contract_id  # type: ignore[attr-defined]
            )

        return _via_contract

    if spec.kind == ScopeKind.VIA_PAYMENT_CONTRACT:
        model = spec.model

        def _via_payment(stmt: Select, tenant_id: UUID) -> Select:
            return apply_via_payment_contract(
                stmt, tenant_id=tenant_id, payment_id_column=model.payment_id  # type: ignore[attr-defined]
            )

        return _via_payment

    return None
