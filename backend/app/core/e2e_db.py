"""Gestão de bases de dados efémeras para testes E2E."""
from __future__ import annotations

import os
import subprocess
import sys
import uuid
from pathlib import Path

from sqlalchemy import text
from sqlalchemy.engine.url import make_url
from sqlalchemy.ext.asyncio import create_async_engine

from app.core.e2e_safety import E2E_EPHEMERAL_PREFIX, database_name_from_url

BACKEND_ROOT = Path(__file__).resolve().parents[2]

# Ligação administrativa apenas para CREATE/DROP DATABASE (nunca para dados E2E).
DEFAULT_ADMIN_DATABASE_URL = 'postgresql+asyncpg://fjinvestimentos@127.0.0.1:5432/postgres'
DEFAULT_APP_DATABASE_URL = 'postgresql+asyncpg://fglc:fglc_secret@127.0.0.1:5432/fglc_erp'


def admin_database_url(source_url: str) -> str:
    custom = os.environ.get('E2E_ADMIN_DATABASE_URL', '').strip()
    if custom:
        return custom
    return DEFAULT_ADMIN_DATABASE_URL


def app_database_url(source_url: str | None = None) -> str:
    return (
        (source_url or '').strip()
        or os.environ.get('DATABASE_URL', '').strip()
        or DEFAULT_APP_DATABASE_URL
    )


def replace_database_name(url: str, new_db: str) -> str:
    parsed = make_url(url)
    return parsed.set(database=new_db).render_as_string(hide_password=False)


async def create_ephemeral_database(source_url: str | None = None) -> str:
    """Cria base temporária, aplica migrações e seed mínimo."""
    base_url = app_database_url(source_url)
    app_url = make_url(base_url)

    db_name = f'{E2E_EPHEMERAL_PREFIX}{uuid.uuid4().hex[:10]}'
    admin_url = admin_database_url(base_url)
    e2e_url = replace_database_name(base_url, db_name)
    db_owner = app_url.username or 'fglc'

    admin_engine = create_async_engine(admin_url, isolation_level='AUTOCOMMIT')
    try:
        async with admin_engine.connect() as conn:
            await conn.execute(text(f'CREATE DATABASE "{db_name}" OWNER "{db_owner}"'))
    finally:
        await admin_engine.dispose()

    try:
        _run_with_database_url(e2e_url, [sys.executable, '-m', 'alembic', 'upgrade', 'head'])
        _run_with_database_url(e2e_url, [sys.executable, '-m', 'app.scripts.seed_rbac'])
        _run_with_database_url(e2e_url, [sys.executable, '-m', 'app.scripts.seed_demo'])
    except Exception:
        await drop_ephemeral_database(e2e_url)
        raise

    return e2e_url


async def drop_ephemeral_database(url: str) -> None:
    db_name = database_name_from_url(url)
    if not db_name.startswith(E2E_EPHEMERAL_PREFIX):
        return

    admin_url = admin_database_url(url)
    admin_engine = create_async_engine(admin_url, isolation_level='AUTOCOMMIT')
    try:
        async with admin_engine.connect() as conn:
            await conn.execute(
                text(
                    'SELECT pg_terminate_backend(pid) FROM pg_stat_activity '
                    'WHERE datname = :db AND pid <> pg_backend_pid()'
                ),
                {'db': db_name},
            )
            await conn.execute(text(f'DROP DATABASE IF EXISTS "{db_name}"'))
    finally:
        await admin_engine.dispose()


def _run_with_database_url(database_url: str, command: list[str]) -> None:
    env = os.environ.copy()
    env['DATABASE_URL'] = database_url
    env['E2E_DATABASE_URL'] = database_url
    env['DEBUG'] = 'false'
    env['PYTHONPATH'] = str(BACKEND_ROOT)
    subprocess.run(command, cwd=BACKEND_ROOT, env=env, check=True)
