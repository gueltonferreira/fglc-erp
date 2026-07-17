"""PostgreSQL backup validation and connection helpers."""

from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from sqlalchemy.engine.url import make_url

BACKEND_ROOT = Path(__file__).resolve().parents[2]
REPO_ROOT = BACKEND_ROOT.parent
DEFAULT_BACKUP_DIR = REPO_ROOT / 'backups'


@dataclass(frozen=True)
class PgConnection:
    host: str
    port: int
    user: str
    password: str
    database: str
    docker_container: str | None = None

    @property
    def uses_docker(self) -> bool:
        return bool(self.docker_container)


def _detect_docker_container() -> str | None:
    explicit = os.environ.get('BACKUP_DOCKER_CONTAINER', '').strip()
    if explicit:
        return explicit
    try:
        result = subprocess.run(
            ['docker', 'ps', '--format', '{{.Names}}'],
            capture_output=True,
            text=True,
            check=True,
        )
        names = {line.strip() for line in result.stdout.splitlines() if line.strip()}
    except (FileNotFoundError, subprocess.CalledProcessError):
        return None
    for candidate in ('fglc-db-prod', 'fglc-db'):
        if candidate in names:
            return candidate
    return None


def resolve_pg_connection() -> PgConnection:
    """Resolve PostgreSQL connection from env (.env / docker-compose / app settings)."""
    user = os.environ.get('POSTGRES_USER', '').strip()
    password = os.environ.get('POSTGRES_PASSWORD', '').strip()
    database = os.environ.get('POSTGRES_DB', '').strip()
    host = os.environ.get('POSTGRES_HOST', '').strip()
    port_raw = os.environ.get('POSTGRES_PORT', '').strip()

    database_url = os.environ.get('DATABASE_URL', '').strip()
    if not database_url:
        from app.core.config import settings

        database_url = settings.database_url.strip()

    if database_url:
        parsed = make_url(database_url.replace('postgresql+asyncpg', 'postgresql', 1))
        user = user or (parsed.username or '')
        password = password or (parsed.password or '')
        database = database or (parsed.database or '')
        host = host or (parsed.host or '')
        if not port_raw and parsed.port:
            port_raw = str(parsed.port)

    if not user or not database:
        raise RuntimeError(
            'Missing database credentials. Set POSTGRES_USER/POSTGRES_DB or DATABASE_URL.'
        )

    docker_container = _detect_docker_container()
    if host == 'db' and not docker_container:
        host = 'localhost'
    if not host:
        host = 'db' if docker_container else 'localhost'

    port = int(port_raw or '5432')
    return PgConnection(
        host=host,
        port=port,
        user=user,
        password=password,
        database=database,
        docker_container=docker_container if host in {'db', 'localhost', '127.0.0.1'} else None,
    )


def _run_command(command: list[str], *, env: dict[str, str] | None = None) -> subprocess.CompletedProcess[str]:
    merged = os.environ.copy()
    if env:
        merged.update(env)
    return subprocess.run(command, capture_output=True, text=True, env=merged, check=False)


def pg_dump_custom(output_path: Path, conn: PgConnection) -> None:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    if conn.uses_docker:
        remote = f'/tmp/{output_path.name}'
        proc = _run_command(
            [
                'docker',
                'exec',
                '-e',
                f'PGPASSWORD={conn.password}',
                conn.docker_container or '',
                'pg_dump',
                '-U',
                conn.user,
                '-d',
                conn.database,
                '-Fc',
                '-f',
                remote,
            ]
        )
        if proc.returncode != 0:
            raise RuntimeError(proc.stderr.strip() or 'pg_dump failed inside docker')
        copy = _run_command(['docker', 'cp', f'{conn.docker_container}:{remote}', str(output_path)])
        if copy.returncode != 0:
            raise RuntimeError(copy.stderr.strip() or 'docker cp failed')
        _run_command(['docker', 'exec', conn.docker_container or '', 'rm', '-f', remote])
        return

    proc = _run_command(
        [
            'pg_dump',
            '-h',
            conn.host,
            '-p',
            str(conn.port),
            '-U',
            conn.user,
            '-d',
            conn.database,
            '-Fc',
            '-f',
            str(output_path),
        ],
        env={'PGPASSWORD': conn.password},
    )
    if proc.returncode != 0:
        raise RuntimeError(proc.stderr.strip() or 'pg_dump failed')


def _database_exists(conn: PgConnection, database: str) -> bool:
    query = f"SELECT 1 FROM pg_database WHERE datname = '{database}'"
    if conn.uses_docker:
        proc = _run_command(
            [
                'docker',
                'exec',
                '-e',
                f'PGPASSWORD={conn.password}',
                conn.docker_container or '',
                'psql',
                '-U',
                conn.user,
                '-d',
                'postgres',
                '-tAc',
                query,
            ]
        )
    else:
        proc = _run_command(
            [
                'psql',
                '-h',
                conn.host,
                '-p',
                str(conn.port),
                '-U',
                conn.user,
                '-d',
                'postgres',
                '-tAc',
                query,
            ],
            env={'PGPASSWORD': conn.password},
        )
    return proc.returncode == 0 and (proc.stdout or '').strip() == '1'


def ensure_target_database(conn: PgConnection, target_database: str) -> None:
    if target_database == conn.database or _database_exists(conn, target_database):
        return
    create_sql = f'CREATE DATABASE "{target_database}" OWNER "{conn.user}"'
    if conn.uses_docker:
        proc = _run_command(
            [
                'docker',
                'exec',
                '-e',
                f'PGPASSWORD={conn.password}',
                conn.docker_container or '',
                'psql',
                '-U',
                conn.user,
                '-d',
                'postgres',
                '-v',
                'ON_ERROR_STOP=1',
                '-c',
                create_sql,
            ]
        )
    else:
        proc = _run_command(
            [
                'psql',
                '-h',
                conn.host,
                '-p',
                str(conn.port),
                '-U',
                conn.user,
                '-d',
                'postgres',
                '-v',
                'ON_ERROR_STOP=1',
                '-c',
                create_sql,
            ],
            env={'PGPASSWORD': conn.password},
        )
    if proc.returncode != 0 and 'already exists' not in (proc.stderr or '').lower():
        raise RuntimeError(proc.stderr.strip() or f'Could not create database {target_database}')


def pg_restore_custom(
    backup_path: Path,
    conn: PgConnection,
    *,
    target_database: str | None = None,
) -> None:
    database = target_database or conn.database
    ensure_target_database(conn, database)
    if conn.uses_docker:
        remote = f'/tmp/{backup_path.name}'
        copy = _run_command(['docker', 'cp', str(backup_path), f'{conn.docker_container}:{remote}'])
        if copy.returncode != 0:
            raise RuntimeError(copy.stderr.strip() or 'docker cp failed')
        proc = _run_command(
            [
                'docker',
                'exec',
                '-e',
                f'PGPASSWORD={conn.password}',
                conn.docker_container or '',
                'pg_restore',
                '-U',
                conn.user,
                '-d',
                database,
                '--clean',
                '--if-exists',
                '--no-owner',
                '--no-acl',
                remote,
            ]
        )
        _run_command(['docker', 'exec', conn.docker_container or '', 'rm', '-f', remote])
        if proc.returncode != 0:
            raise RuntimeError(proc.stderr.strip() or 'pg_restore failed inside docker')
        return

    proc = _run_command(
        [
            'pg_restore',
            '-h',
            conn.host,
            '-p',
            str(conn.port),
            '-U',
            conn.user,
            '-d',
            database,
            '--clean',
            '--if-exists',
            '--no-owner',
            '--no-acl',
            str(backup_path),
        ],
        env={'PGPASSWORD': conn.password},
    )
    if proc.returncode != 0:
        raise RuntimeError(proc.stderr.strip() or 'pg_restore failed')


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open('rb') as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b''):
            digest.update(chunk)
    return digest.hexdigest()


def write_manifest(backup_path: Path, conn: PgConnection) -> Path:
    manifest_path = backup_path.with_suffix(backup_path.suffix + '.manifest.json')
    payload = {
        'created_at': datetime.now(UTC).isoformat(),
        'database': conn.database,
        'format': 'pg_custom',
        'size_bytes': backup_path.stat().st_size,
        'checksum_sha256': sha256_file(backup_path),
        'host': conn.host,
        'docker_container': conn.docker_container,
    }
    manifest_path.write_text(json.dumps(payload, indent=2) + '\n', encoding='utf-8')
    return manifest_path


def validate_backup_file(backup_path: Path, *, manifest_path: Path | None = None) -> dict[str, Any]:
    """Validate a pg_dump custom-format backup file."""
    if not backup_path.is_file():
        raise ValueError(f'Backup file not found: {backup_path}')
    size = backup_path.stat().st_size
    if size <= 0:
        raise ValueError(f'Backup file is empty: {backup_path}')

    proc = _run_command(['pg_restore', '--list', str(backup_path)])
    if proc.returncode != 0:
        raise ValueError(proc.stderr.strip() or 'pg_restore --list failed')

    entries = [line for line in proc.stdout.splitlines() if line.strip()]
    if not entries:
        raise ValueError('Backup archive contains no restore entries')

    result: dict[str, Any] = {
        'path': str(backup_path),
        'size_bytes': size,
        'entry_count': len(entries),
        'valid': True,
    }

    manifest = manifest_path or backup_path.with_suffix(backup_path.suffix + '.manifest.json')
    if manifest.is_file():
        data = json.loads(manifest.read_text(encoding='utf-8'))
        result['manifest'] = data
        if data.get('size_bytes') != size:
            raise ValueError('Manifest size_bytes does not match backup file size')
        if data.get('checksum_sha256') != sha256_file(backup_path):
            raise ValueError('Manifest checksum does not match backup file')

    return result


def default_backup_path(output_dir: Path | None = None) -> Path:
    directory = output_dir or Path(os.environ.get('BACKUP_DIR', str(DEFAULT_BACKUP_DIR)))
    timestamp = datetime.now(UTC).strftime('%Y%m%d_%H%M%S')
    db = os.environ.get('POSTGRES_DB', 'fglc_erp')
    return directory / f'{db}_{timestamp}.dump'


def main(argv: list[str] | None = None) -> int:
    args = argv if argv is not None else sys.argv[1:]
    if not args or args[0] != 'validate':
        print('Usage: python -m app.scripts.backup_tools validate <backup.dump>', file=sys.stderr)
        return 2

    backup_path = Path(args[1]).expanduser().resolve()
    try:
        result = validate_backup_file(backup_path)
    except ValueError as exc:
        print(f'INVALID: {exc}', file=sys.stderr)
        return 1

    print(json.dumps(result, indent=2))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
