"""Phase 2.6 — Commercial Integration Readiness tests (no backfill / no wiring)."""

from __future__ import annotations

import importlib
import uuid

import pytest
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

from app.core import tenant_flags
from app.core.config import settings
from app.core.database import AsyncSessionLocal
from app.models.tenant import FGLC_TENANT_ID
from app.models.real_estate import Client, Contract, Development, Lot
from app.modules.commercial_tenancy.adapters import ADAPTER_REGISTRY
from app.modules.commercial_tenancy.adapters.client_adapter import ClientCommercialAdapter
from app.modules.commercial_tenancy.adapters.development_adapter import DevelopmentCommercialAdapter
from app.modules.commercial_tenancy.adapters.lot_adapter import LotCommercialAdapter
from app.modules.commercial_tenancy.adapters.sales_adapter import SalesCommercialAdapter
from app.modules.commercial_tenancy.services.readiness_service import CommercialReadinessService
from app.platform.tenancy.exceptions import TenantScopeViolation


async def _db() -> AsyncSession:
    return AsyncSessionLocal()


# ── Flags ────────────────────────────────────────────────────────────────────


def test_01_readiness_flag_default_off():
    assert settings.commercial_tenancy_readiness_enabled is False


def test_02_wiring_permanently_off_in_phase_26():
    assert tenant_flags.commercial_tenancy_wiring_enabled() is False


def test_03_readiness_requires_foundations(monkeypatch):
    monkeypatch.setattr(settings, "tenant_foundations_enabled", False)
    monkeypatch.setattr(settings, "commercial_tenancy_readiness_enabled", True)
    assert tenant_flags.commercial_tenancy_readiness_enabled() is False


def test_04_readiness_on_when_foundations_and_flag(monkeypatch):
    monkeypatch.setattr(settings, "tenant_foundations_enabled", True)
    monkeypatch.setattr(settings, "commercial_tenancy_readiness_enabled", True)
    assert tenant_flags.commercial_tenancy_readiness_enabled() is True
    assert tenant_flags.commercial_tenancy_wiring_enabled() is False


# ── Catalog / readiness service ──────────────────────────────────────────────


def test_05_all_commercial_modules_have_adapters():
    expected = {
        "sales",
        "reservations",
        "receipts",
        "finance",
        "documentation",
        "contracts",
        "clients",
        "lots",
        "developments",
    }
    assert set(CommercialReadinessService.covered_modules()) == expected
    assert set(ADAPTER_REGISTRY.keys()) == expected


def test_06_status_reports_no_mutation_no_wiring():
    status = CommercialReadinessService.status()
    assert status["phase"] == "2.6"
    assert status["backfill_executed"] is False
    assert status["commercial_tables_altered"] is False
    assert status["production_paths_changed"] is False
    assert status["wiring_enabled"] is False
    assert status["adapters_ready"] == 9
    for adapter in status["adapters"]:
        assert adapter["adapter_ready"] is True
        assert adapter["wired_to_routers"] is False
        assert adapter["backfill_executed"] is False
        assert adapter["mutates_commercial_data"] is False


def test_07_module_ready_helpers():
    assert CommercialReadinessService.module_ready("sales") is True
    assert CommercialReadinessService.module_ready("unknown") is False


# ── Adapters consume domain infrastructure ───────────────────────────────────


@pytest.mark.asyncio
async def test_08_development_adapter_lists_fglc_only():
    db = await _db()
    try:
        rows = await DevelopmentCommercialAdapter.list_developments(
            db, tenant_id=FGLC_TENANT_ID, limit=5
        )
        for d in rows:
            assert d.tenant_id == FGLC_TENANT_ID
        await db.rollback()
    finally:
        await db.close()


@pytest.mark.asyncio
async def test_09_lot_adapter_scopes_via_development():
    db = await _db()
    try:
        lots = await LotCommercialAdapter.list_lots(db, tenant_id=FGLC_TENANT_ID, limit=5)
        for lot in lots:
            dev = await db.get(Development, lot.development_id)
            assert dev is not None
            assert dev.tenant_id == FGLC_TENANT_ID
        await db.rollback()
    finally:
        await db.close()


@pytest.mark.asyncio
async def test_10_client_adapter_assert_and_belong():
    db = await _db()
    try:
        client = (
            await db.execute(
                select(Client).where(
                    Client.tenant_id == FGLC_TENANT_ID, Client.deleted_at.is_(None)
                ).limit(1)
            )
        ).scalar_one_or_none()
        if client is None:
            pytest.skip("no FGLC client")
        tid = await ClientCommercialAdapter.assert_client_in_tenant(
            db, client.id, tenant_id=FGLC_TENANT_ID
        )
        assert tid == FGLC_TENANT_ID
        assert await ClientCommercialAdapter.client_belongs_to_tenant(
            db, client.id, FGLC_TENANT_ID
        )
        await db.rollback()
    finally:
        await db.close()


@pytest.mark.asyncio
async def test_11_sales_adapter_list_contracts_read_only():
    db = await _db()
    try:
        before = (await db.execute(select(func.count()).select_from(Contract))).scalar_one()
        await SalesCommercialAdapter.list_contracts(db, tenant_id=FGLC_TENANT_ID, limit=3)
        after = (await db.execute(select(func.count()).select_from(Contract))).scalar_one()
        assert after == before
        await db.rollback()
    finally:
        await db.close()


@pytest.mark.asyncio
async def test_12_adapter_rejects_unknown_entity():
    db = await _db()
    try:
        with pytest.raises(TenantScopeViolation):
            await LotCommercialAdapter.assert_lot_in_tenant(
                db, uuid.uuid4(), tenant_id=FGLC_TENANT_ID
            )
        await db.rollback()
    finally:
        await db.close()


# ── Legacy commercial modules untouched ──────────────────────────────────────


LEGACY_IMPORTS = [
    ("app.modules.sales.services.sale_service", "SaleService"),
    ("app.modules.sales.services.contract_service", "ContractService"),
    ("app.modules.reservations.services.reservation_service", "ReservationService"),
    ("app.modules.receipts.services.receipt_service", "ReceiptService"),
    ("app.modules.documentation.services.documentation_service", "SaleDocumentationService"),
    ("app.services.client_service", "ClientService"),
    ("app.services.lot_service", "LotService"),
    ("app.services.development_service", "DevelopmentService"),
    ("app.modules.sales.api.router", "router"),
    ("app.modules.reservations.api.router", "router"),
    ("app.modules.receipts.api.router", "router"),
    ("app.modules.finance.api.router", "router"),
    ("app.modules.contracts.api.router", "router"),
    ("app.api.v1.auth", "router"),
]


@pytest.mark.parametrize("module_path,symbol", LEGACY_IMPORTS)
def test_13_legacy_commercial_symbols_importable(module_path: str, symbol: str):
    mod = importlib.import_module(module_path)
    assert hasattr(mod, symbol)


def test_14_commercial_routers_do_not_import_adapters():
    """Production paths must not reference commercial_tenancy adapters yet."""
    commercial_modules = [
        "app.modules.sales.api.router",
        "app.modules.reservations.api.router",
        "app.modules.receipts.api.router",
        "app.modules.finance.api.router",
        "app.modules.documentation.api.router",
        "app.modules.contracts.api.router",
        "app.modules.sales.services.sale_service",
        "app.modules.receipts.services.receipt_service",
        "app.modules.reservations.services.reservation_service",
    ]
    for path in commercial_modules:
        mod = importlib.import_module(path)
        src = getattr(mod, "__file__", None)
        assert src is not None
        text = open(src, encoding="utf-8").read()
        assert "commercial_tenancy" not in text
        assert "CommercialAdapter" not in text


def test_15_platform_router_registers_commercial_tenancy():
    from app.api.v1.router import api_router

    paths = [getattr(r, "path", "") for r in api_router.routes]
    assert any("commercial-tenancy" in p for p in paths)


def test_16_api_gate_helper_404_when_off(monkeypatch):
    from fastapi import HTTPException
    from app.modules.commercial_tenancy.api.router import _require_readiness_enabled

    monkeypatch.setattr(settings, "tenant_foundations_enabled", True)
    monkeypatch.setattr(settings, "commercial_tenancy_readiness_enabled", False)
    with pytest.raises(HTTPException) as exc:
        _require_readiness_enabled()
    assert exc.value.status_code == 404


def test_17_api_gate_allows_when_on(monkeypatch):
    from app.modules.commercial_tenancy.api.router import _require_readiness_enabled

    monkeypatch.setattr(settings, "tenant_foundations_enabled", True)
    monkeypatch.setattr(settings, "commercial_tenancy_readiness_enabled", True)
    _require_readiness_enabled()  # must not raise


def test_18_no_alembic_commercial_migration_in_phase():
    """Phase 2.6 must not ship commercial-table alembic revisions."""
    import pathlib

    versions = pathlib.Path(__file__).resolve().parents[1] / "alembic" / "versions"
    recent = sorted(versions.glob("*.py"))[-5:]
    for path in recent:
        text = path.read_text(encoding="utf-8")
        # readiness must not add tenant_id to commercial join tables
        if "043" in path.name or "commercial" in path.name.lower():
            assert "alter_table('lots'" not in text.lower()
            assert "alter_table('contracts'" not in text.lower()


@pytest.mark.asyncio
async def test_19_adapter_does_not_change_lot_count():
    db = await _db()
    try:
        before = (await db.execute(select(func.count()).select_from(Lot))).scalar_one()
        await LotCommercialAdapter.list_lots(db, tenant_id=FGLC_TENANT_ID, limit=10)
        after = (await db.execute(select(func.count()).select_from(Lot))).scalar_one()
        assert after == before
        await db.rollback()
    finally:
        await db.close()


def test_20_fglc_auth_still_importable():
    from app.api.v1 import auth as auth_module

    assert hasattr(auth_module, "router")
