"""Testes da protecção E2E — base principal nunca mutada."""
import os

import pytest

from app.core.e2e_safety import (
    E2ESafetyError,
    database_name_from_url,
    is_dedicated_e2e_database,
    is_protected_database,
    require_e2e_safe_from_env,
)


def test_database_name_from_asyncpg_url():
    url = 'postgresql+asyncpg://fglc:secret@localhost:5432/fglc_erp'
    assert database_name_from_url(url) == 'fglc_erp'


def test_main_database_is_protected():
    assert is_protected_database('postgresql+asyncpg://u:p@localhost:5432/fglc_erp') is True


def test_ephemeral_database_is_allowed():
    url = 'postgresql+asyncpg://u:p@localhost:5432/fglc_erp_e2e_abc123'
    assert is_dedicated_e2e_database('fglc_erp_e2e_abc123') is True
    assert is_protected_database(url) is False


def test_dedicated_test_database_is_allowed():
    url = 'postgresql+asyncpg://u:p@localhost:5432/fglc_erp_test'
    assert is_protected_database(url) is False


def test_abort_on_main_database(monkeypatch):
    monkeypatch.delenv('E2E_DATABASE_URL', raising=False)
    monkeypatch.setenv('DATABASE_URL', 'postgresql+asyncpg://fglc:secret@localhost:5432/fglc_erp')
    monkeypatch.setenv('APP_ENV', 'development')
    monkeypatch.delenv('ALLOW_E2E_ON_MAIN', raising=False)
    with pytest.raises(E2ESafetyError, match='base principal'):
        require_e2e_safe_from_env()


def test_abort_on_production(monkeypatch):
    monkeypatch.setenv('E2E_DATABASE_URL', 'postgresql+asyncpg://u:p@localhost:5432/fglc_erp_e2e_x')
    monkeypatch.setenv('APP_ENV', 'production')
    with pytest.raises(E2ESafetyError, match='production'):
        require_e2e_safe_from_env()


def test_allows_ephemeral_database(monkeypatch):
    monkeypatch.setenv('E2E_DATABASE_URL', 'postgresql+asyncpg://u:p@localhost:5432/fglc_erp_e2e_x')
    monkeypatch.setenv('APP_ENV', 'test')
    url = require_e2e_safe_from_env()
    assert 'fglc_erp_e2e_x' in url
