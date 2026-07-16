"""Architecture boundary tests for Zentra Platform vs FGLC client pack."""

from __future__ import annotations

import ast
from pathlib import Path

import pytest

from app.clients.fglc.branding import COMPANY_TRADE_NAME, PROTECTED_USER_EMAILS
from app.core.config import settings
from app.core.uam_constants import PROTECTED_USER_EMAILS as UAM_PROTECTED
from app.modules.company.constants import default_company_payload
from app.platform.boundaries import (
    CORE_MUST_NOT_IMPORT_CLIENT,
    FGLC_CLIENT_MODULES,
    ZENTRA_CORE_MODULES,
    ZENTRA_VERTICAL_MODULES,
)
from app.platform.registry import get_active_client_id, load_client_pack
from app.scripts import vila_cumbula_catalog as shim_catalog


BACKEND_APP = Path(__file__).resolve().parents[1] / 'app'


def test_client_id_defaults_to_fglc():
    assert settings.client_id == 'fglc'
    assert get_active_client_id() == 'fglc'


def test_fglc_client_pack_loads():
    from app.platform.plugins import ExtensionPoint, list_hooks

    pack = load_client_pack()
    assert pack is not None
    assert pack.client_id == 'fglc'
    assert pack.display_name == 'FGLC ERP'
    hooks = list_hooks(ExtensionPoint.STARTUP_EARLY)
    owners = hooks.get(str(ExtensionPoint.STARTUP_EARLY), [])
    assert any('fglc' in owner for owner in owners)


def test_branding_feeds_company_defaults():
    payload = default_company_payload()
    assert payload['trade_name'] == COMPANY_TRADE_NAME
    assert payload['email'] in PROTECTED_USER_EMAILS
    assert UAM_PROTECTED == PROTECTED_USER_EMAILS


def test_vila_cumbula_shim_preserves_imports():
    assert shim_catalog.DEVELOPMENT_NAME == 'Vila Cumbula'
    assert shim_catalog.EXPECTED_LOT_COUNT == 759


def test_boundary_inventories_are_non_empty():
    assert len(ZENTRA_CORE_MODULES) >= 10
    assert len(ZENTRA_VERTICAL_MODULES) >= 10
    assert len(FGLC_CLIENT_MODULES) >= 5


def _module_path(dotted: str) -> Path | None:
    rel = Path(*dotted.split('.'))
    # strip leading app/
    parts = list(rel.parts)
    if parts[0] == 'app':
        parts = parts[1:]
    base = BACKEND_APP.joinpath(*parts)
    if base.with_suffix('.py').exists():
        return base.with_suffix('.py')
    if (base / '__init__.py').exists():
        return base / '__init__.py'
    return None


@pytest.mark.parametrize('dotted', CORE_MUST_NOT_IMPORT_CLIENT)
def test_core_modules_do_not_import_clients_fglc(dotted: str):
    path = _module_path(dotted)
    if path is None:
        pytest.skip(f'Module path not found for {dotted}')
    tree = ast.parse(path.read_text(encoding='utf-8'), filename=str(path))
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                assert not alias.name.startswith('app.clients'), (
                    f'{dotted} imports client pack {alias.name}'
                )
        elif isinstance(node, ast.ImportFrom) and node.module:
            assert not node.module.startswith('app.clients'), (
                f'{dotted} imports from client pack {node.module}'
            )


def test_health_exposes_platform_and_client(client):
    response = client.get('/health')
    assert response.status_code == 200
    body = response.json()
    assert body['status'] == 'healthy'
    assert body['platform'] == 'zentra'
    assert body['client'] == 'fglc'
    assert body['tenant'] == 'fglc'
