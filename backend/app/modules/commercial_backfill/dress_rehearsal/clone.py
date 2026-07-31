"""Clone source DB into an isolated dress-rehearsal database + filesystem backup."""

from __future__ import annotations

import datetime
import os
import subprocess
from pathlib import Path
from typing import Any
from urllib.parse import urlparse
import re

from sqlalchemy.engine.url import make_url

from app.core.e2e_db import admin_database_url
from app.modules.commercial_backfill.dress_rehearsal.constants import DRESS_DB_NAME
from app.modules.commercial_backfill.dress_rehearsal.safety import (
    assert_clone_target,
    assert_source_is_not_remote_prod,
    database_name_from_url,
)

BACKEND_ROOT = Path(__file__).resolve().parents[4]
BACKUP_DIR = BACKEND_ROOT / "uploads" / "dress_rehearsal_backups"


def _sync_url(async_url: str) -> str:
    return re.sub(r"\+asyncpg", "", async_url, count=1)


def _env_for_psql(url: str) -> dict[str, str]:
    parsed = make_url(url)
    env = os.environ.copy()
    if parsed.password:
        env["PGPASSWORD"] = str(parsed.password)
    return env


def _psql_base(url: str) -> list[str]:
    parsed = make_url(url)
    return [
        "-h",
        parsed.host or "127.0.0.1",
        "-p",
        str(parsed.port or 5432),
        "-U",
        parsed.username or "fglc",
    ]


async def ensure_clone(*, source_url: str, clone_name: str = DRESS_DB_NAME) -> dict[str, Any]:
    """Create/replace dress-rehearsal DB as a physical copy of source (pg_dump/restore)."""
    assert_source_is_not_remote_prod(source_url)
    src_name = database_name_from_url(source_url)
    parsed = make_url(source_url)
    clone_url = parsed.set(database=clone_name).render_as_string(hide_password=False)
    assert_clone_target(clone_url)

    admin_url = admin_database_url(source_url)
    # Prefer OS-level createdb/dropdb (superuser peer auth) over app role.
    env = _env_for_psql(admin_url)
    drop = [
        "dropdb",
        *_psql_base(admin_url),
        "--if-exists",
        clone_name,
    ]
    create = [
        "createdb",
        *_psql_base(admin_url),
        "-O",
        parsed.username or "fglc",
        clone_name,
    ]
    subprocess.run(drop, env=env, check=False)
    subprocess.run(create, env=env, check=True)

    BACKUP_DIR.mkdir(parents=True, exist_ok=True)
    stamp = datetime.datetime.now(datetime.UTC).strftime("%Y%m%dT%H%M%SZ")
    dump_path = BACKUP_DIR / f"{clone_name}_{stamp}.dump"

    # Dump SOURCE (read-only) then restore into clone
    dump_cmd = [
        "pg_dump",
        *_psql_base(source_url),
        "-Fc",
        "-d",
        src_name,
        "-f",
        str(dump_path),
    ]
    subprocess.run(dump_cmd, env=_env_for_psql(source_url), check=True)

    restore_cmd = [
        "pg_restore",
        *_psql_base(clone_url),
        "-d",
        clone_name,
        "--no-owner",
        "--role",
        parsed.username or "fglc",
        str(dump_path),
    ]
    result = subprocess.run(restore_cmd, env=_env_for_psql(clone_url), check=False)
    if result.returncode > 1:
        raise RuntimeError(f"pg_restore failed with code {result.returncode}")

    return {
        "ok": True,
        "source_db": src_name,
        "clone_db": clone_name,
        "clone_url": clone_url,
        "backup_path": str(dump_path),
        "source_untouched": True,
    }


async def backup_clone(*, clone_url: str) -> dict[str, Any]:
    assert_clone_target(clone_url)
    name = database_name_from_url(clone_url)
    BACKUP_DIR.mkdir(parents=True, exist_ok=True)
    stamp = datetime.datetime.now(datetime.UTC).strftime("%Y%m%dT%H%M%SZ")
    path = BACKUP_DIR / f"{name}_pre_apply_{stamp}.dump"
    cmd = [
        "pg_dump",
        *_psql_base(clone_url),
        "-Fc",
        "-d",
        name,
        "-f",
        str(path),
    ]
    subprocess.run(cmd, env=_env_for_psql(clone_url), check=True)
    return {"ok": True, "backup_path": str(path), "database": name}
