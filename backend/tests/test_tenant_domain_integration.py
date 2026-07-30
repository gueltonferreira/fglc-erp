"""Phase 2.5 — Tenant Domain Integration tests (no backfill / no schema changes)."""

from __future__ import annotations

import uuid

import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import AsyncSessionLocal
from app.models.tenant import FGLC_TENANT_ID
from app.models.real_estate import Client, Contract, Development, Lot
from app.platform.domain.entity_registry import (
    ScopeKind,
    get_scope_spec,
    list_scope_specs,
    scope_applier_for,
)
from app.platform.domain.guard import DomainTenantGuard
from app.platform.domain.query import TenantAwareQuery
from app.platform.domain.repository import TenantAwareRepository
from app.platform.domain.rbac import DomainTenantRBAC
from app.platform.tenancy.context import TenantContext, tenant_context
from app.platform.tenancy.exceptions import TenantScopeViolation
from app.modules.domain_tenancy.services.domain_services import (
    ClientDomainService,
    ContractDomainService,
    DevelopmentDomainService,
    DomainScopeCatalog,
    LotDomainService,
)


async def _db() -> AsyncSession:
    return AsyncSessionLocal()


# ── Registry ─────────────────────────────────────────────────────────────────


def test_01_catalog_lists_direct_and_join_strategies():
    specs = list_scope_specs()
    kinds = {s["entity_type"]: s["kind"] for s in specs}
    assert kinds["development"] == "direct"
    assert kinds["client"] == "direct"
    assert kinds["lot"] == "via_development"
    assert kinds["contract"] == "via_lot_development"
    assert kinds["payment"] == "via_contract_lot"
    assert kinds["receipt"] == "via_payment_contract"


def test_02_lot_requires_future_backfill_flag():
    spec = get_scope_spec("lot")
    assert spec is not None
    assert spec.backfill_required is True
    assert spec.kind == ScopeKind.VIA_DEVELOPMENT


def test_03_direct_entities_no_backfill_required():
    for et in ("development", "client", "user"):
        spec = get_scope_spec(et)
        assert spec is not None
        assert spec.backfill_required is False
        assert spec.kind == ScopeKind.DIRECT


def test_04_unknown_entity_has_no_applier():
    assert scope_applier_for("unknown_xyz") is None


def test_05_domain_catalog_service():
    cat = DomainScopeCatalog.catalog()
    assert any(e["entity_type"] == "lot" for e in cat)
    assert DomainScopeCatalog.strategy_for("contract") == "via_lot_development"


# ── Query builder ────────────────────────────────────────────────────────────


def test_06_query_strategy_kind():
    assert TenantAwareQuery.strategy_kind("lot") == "via_development"
    assert TenantAwareQuery.strategy_kind("development") == "direct"


def test_07_select_development_includes_tenant_filter():
    ctx = TenantContext(tenant_id=FGLC_TENANT_ID, slug="fglc", client_pack="fglc")
    with tenant_context(ctx):
        stmt = TenantAwareQuery.select_entity(Development, entity_type="development")
        sql = str(stmt.compile(compile_kwargs={"literal_binds": False}))
        assert "tenant_id" in sql.lower()


def test_08_select_lot_joins_development():
    ctx = TenantContext(tenant_id=FGLC_TENANT_ID, slug="fglc", client_pack="fglc")
    with tenant_context(ctx):
        stmt = TenantAwareQuery.select_entity(Lot, entity_type="lot")
        sql = str(stmt.compile(compile_kwargs={"literal_binds": False})).lower()
        assert "developments" in sql
        assert "tenant_id" in sql


def test_09_select_contract_joins_lot_and_development():
    ctx = TenantContext(tenant_id=FGLC_TENANT_ID, slug="fglc", client_pack="fglc")
    with tenant_context(ctx):
        stmt = TenantAwareQuery.select_entity(Contract, entity_type="contract")
        sql = str(stmt.compile(compile_kwargs={"literal_binds": False})).lower()
        assert "lots" in sql
        assert "developments" in sql


# ── Repository / domain services (read-only against live FGLC data) ──────────


@pytest.mark.asyncio
async def test_10_development_domain_list_scoped():
    db = await _db()
    try:
        rows = await DevelopmentDomainService.list(db, tenant_id=FGLC_TENANT_ID, limit=5)
        assert isinstance(rows, list)
        for d in rows:
            assert d.tenant_id == FGLC_TENANT_ID
        await db.rollback()
    finally:
        await db.close()


@pytest.mark.asyncio
async def test_11_client_domain_list_scoped():
    db = await _db()
    try:
        rows = await ClientDomainService.list(db, tenant_id=FGLC_TENANT_ID, limit=5)
        for c in rows:
            assert c.tenant_id == FGLC_TENANT_ID
        await db.rollback()
    finally:
        await db.close()


@pytest.mark.asyncio
async def test_12_lot_domain_list_via_join():
    db = await _db()
    try:
        rows = await LotDomainService.list(db, tenant_id=FGLC_TENANT_ID, limit=5)
        assert isinstance(rows, list)
        # Every returned lot's development must belong to FGLC
        for lot in rows:
            dev = await db.get(Development, lot.development_id)
            assert dev is not None
            assert dev.tenant_id == FGLC_TENANT_ID
        await db.rollback()
    finally:
        await db.close()


@pytest.mark.asyncio
async def test_13_foreign_tenant_returns_empty_developments():
    db = await _db()
    try:
        other = uuid.uuid4()
        rows = await DevelopmentDomainService.list(db, tenant_id=other, limit=10)
        assert rows == []
        await db.rollback()
    finally:
        await db.close()


@pytest.mark.asyncio
async def test_14_foreign_tenant_returns_empty_lots():
    db = await _db()
    try:
        rows = await LotDomainService.list(db, tenant_id=uuid.uuid4(), limit=10)
        assert rows == []
        await db.rollback()
    finally:
        await db.close()


@pytest.mark.asyncio
async def test_15_repo_get_wrong_tenant_returns_none():
    db = await _db()
    try:
        # Pick any FGLC development if present
        result = await db.execute(
            select(Development).where(
                Development.tenant_id == FGLC_TENANT_ID,
                Development.deleted_at.is_(None),
            ).limit(1)
        )
        dev = result.scalar_one_or_none()
        if dev is None:
            pytest.skip("no FGLC development")
        repo = TenantAwareRepository("development", Development)
        found = await repo.get(db, dev.id, tenant_id=uuid.uuid4())
        assert found is None
        await db.rollback()
    finally:
        await db.close()


# ── Guard ────────────────────────────────────────────────────────────────────


@pytest.mark.asyncio
async def test_16_resolve_development_tenant():
    db = await _db()
    try:
        result = await db.execute(
            select(Development).where(Development.tenant_id == FGLC_TENANT_ID).limit(1)
        )
        dev = result.scalar_one_or_none()
        if dev is None:
            pytest.skip("no FGLC development")
        tid = await DomainTenantGuard.resolve_entity_tenant_id(
            db, entity_type="development", entity_id=dev.id
        )
        assert tid == FGLC_TENANT_ID
        await db.rollback()
    finally:
        await db.close()


@pytest.mark.asyncio
async def test_17_resolve_lot_tenant_via_join():
    db = await _db()
    try:
        result = await db.execute(select(Lot).where(Lot.deleted_at.is_(None)).limit(1))
        lot = result.scalar_one_or_none()
        if lot is None:
            pytest.skip("no lot")
        tid = await DomainTenantGuard.resolve_entity_tenant_id(
            db, entity_type="lot", entity_id=lot.id
        )
        assert tid == FGLC_TENANT_ID
        await db.rollback()
    finally:
        await db.close()


@pytest.mark.asyncio
async def test_18_assert_entity_wrong_tenant_raises():
    db = await _db()
    try:
        result = await db.execute(
            select(Development).where(Development.tenant_id == FGLC_TENANT_ID).limit(1)
        )
        dev = result.scalar_one_or_none()
        if dev is None:
            pytest.skip("no FGLC development")
        with pytest.raises(TenantScopeViolation):
            await DomainTenantGuard.assert_entity_in_tenant(
                db,
                entity_type="development",
                entity_id=dev.id,
                tenant_id=uuid.uuid4(),
            )
        await db.rollback()
    finally:
        await db.close()


@pytest.mark.asyncio
async def test_19_client_belongs_to_tenant():
    db = await _db()
    try:
        result = await db.execute(
            select(Client).where(Client.tenant_id == FGLC_TENANT_ID, Client.deleted_at.is_(None)).limit(1)
        )
        client = result.scalar_one_or_none()
        if client is None:
            pytest.skip("no FGLC client")
        assert await DomainTenantGuard.client_belongs_to_tenant(db, client.id, FGLC_TENANT_ID)
        assert not await DomainTenantGuard.client_belongs_to_tenant(db, client.id, uuid.uuid4())
        await db.rollback()
    finally:
        await db.close()


# ── RBAC bridge ──────────────────────────────────────────────────────────────


def test_20_rbac_own_data_helpers_exist():
    class _Auth:
        role_code = "comercial"

        class user:
            id = uuid.uuid4()
            is_superuser = False

    auth = _Auth()
    assert DomainTenantRBAC.own_data_only(auth) is True
    assert DomainTenantRBAC.company_finance(auth) is False


@pytest.mark.asyncio
async def test_21_membership_required_flag_off_allows():
    db = await _db()
    try:
        ok = await DomainTenantRBAC.require_active_membership_if_enforced(
            db, legacy_user_id=uuid.uuid4(), tenant_id=FGLC_TENANT_ID
        )
        assert ok is True  # REQUIRE_ACTIVE_MEMBERSHIP default false
        await db.rollback()
    finally:
        await db.close()


# ── Compatibility / non-goals ────────────────────────────────────────────────


def test_22_no_backfill_markers_in_catalog():
    for s in list_scope_specs():
        assert "backfill_executed" not in s or s.get("backfill_executed") is not True


@pytest.mark.asyncio
async def test_23_contract_domain_list_does_not_mutate():
    db = await _db()
    try:
        before = (await db.execute(select(Contract).limit(1))).scalar_one_or_none()
        await ContractDomainService.list(db, tenant_id=FGLC_TENANT_ID, limit=3)
        after = (await db.execute(select(Contract).limit(1))).scalar_one_or_none()
        if before and after:
            assert before.id == after.id
        await db.rollback()
    finally:
        await db.close()


def test_24_fglc_auth_module_untouched():
    from app.api.v1 import auth as auth_module

    assert hasattr(auth_module, "router")


def test_25_legacy_development_service_still_importable():
    from app.services.development_service import DevelopmentService

    assert hasattr(DevelopmentService, "list")
