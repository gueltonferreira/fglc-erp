"""Backup / restore regression tests."""

from __future__ import annotations

import shutil
import subprocess
import sys
import uuid
from pathlib import Path

import pytest
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import create_async_engine

from app.core.e2e_db import (
    admin_database_url,
    app_database_url,
    drop_ephemeral_database,
    replace_database_name,
)
from app.core.e2e_safety import E2E_EPHEMERAL_PREFIX
from app.models.user import User
from app.scripts.backup_tools import (
    pg_dump_custom,
    pg_restore_custom,
    resolve_pg_connection,
    validate_backup_file,
    write_manifest,
)

pytestmark = pytest.mark.skipif(
    shutil.which('pg_dump') is None or shutil.which('pg_restore') is None,
    reason='PostgreSQL client tools (pg_dump/pg_restore) are required',
)


async def _create_blank_database() -> str:
    base_url = app_database_url()
    db_name = f'{E2E_EPHEMERAL_PREFIX}{uuid.uuid4().hex[:10]}'
    owner = make_url_user(base_url)
    admin_url = admin_database_url(base_url)
    admin_engine = create_async_engine(admin_url, isolation_level='AUTOCOMMIT')
    try:
        async with admin_engine.connect() as conn:
            await conn.execute(text(f'CREATE DATABASE "{db_name}" OWNER "{owner}"'))
    finally:
        await admin_engine.dispose()
    return replace_database_name(base_url, db_name)


def make_url_user(base_url: str) -> str:
    from sqlalchemy.engine.url import make_url

    parsed = make_url(base_url.replace('postgresql+asyncpg', 'postgresql', 1))
    return parsed.username or 'fglc'


async def _admin_exists(database_url: str) -> bool:
    engine = create_async_engine(database_url)
    try:
        async with engine.connect() as conn:
            result = await conn.execute(
                select(User.id).where(User.email == 'admin@fglc.com', User.deleted_at.is_(None))
            )
            return result.scalar_one_or_none() is not None
    finally:
        await engine.dispose()


@pytest.mark.asyncio
async def test_validate_backup_file_rejects_empty(tmp_path: Path):
    bad = tmp_path / 'empty.dump'
    bad.write_bytes(b'')
    with pytest.raises(ValueError, match='empty'):
        validate_backup_file(bad)


@pytest.mark.asyncio
async def test_backup_validate_and_restore_roundtrip(tmp_path: Path):
    target_url = await _create_blank_database()
    backup_path = tmp_path / 'roundtrip.dump'

    try:
        from sqlalchemy.engine.url import make_url

        base_conn = resolve_pg_connection()
        assert await _admin_exists(app_database_url())

        pg_dump_custom(backup_path, base_conn)
        manifest = write_manifest(backup_path, base_conn)
        result = validate_backup_file(backup_path, manifest_path=manifest)
        assert result['valid'] is True
        assert result['entry_count'] > 0

        target_parsed = make_url(target_url.replace('postgresql+asyncpg', 'postgresql', 1))
        pg_restore_custom(
            backup_path,
            base_conn,
            target_database=target_parsed.database,
        )

        assert await _admin_exists(target_url)
    finally:
        await drop_ephemeral_database(target_url)


def test_backup_tools_cli_validate(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    if shutil.which('pg_dump') is None:
        pytest.skip('pg_dump required')

    backup_path = tmp_path / 'cli.dump'
    conn = resolve_pg_connection()
    pg_dump_custom(backup_path, conn)
    write_manifest(backup_path, conn)

    monkeypatch.setenv('PYTHONPATH', str(Path(__file__).resolve().parents[1]))
    proc = subprocess.run(
        [sys.executable, '-m', 'app.scripts.backup_tools', 'validate', str(backup_path)],
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0, proc.stderr
    assert '"valid": true' in proc.stdout.lower() or '"valid": true' in proc.stdout
