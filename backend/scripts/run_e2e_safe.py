#!/usr/bin/env python3
"""Orquestrador seguro de testes E2E — nunca altera a base operacional principal."""
from __future__ import annotations

import argparse
import asyncio
import os
import subprocess
import sys
from pathlib import Path

# Gate de segurança antes de importar ORM (usa apenas env + stdlib).
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.core.e2e_safety import (  # noqa: E402
    E2ESafetyError,
    database_name_from_url,
    format_safety_summary,
    is_protected_database,
    resolve_e2e_database_url,
)
from app.core.e2e_db import create_ephemeral_database, drop_ephemeral_database  # noqa: E402

BACKEND_ROOT = Path(__file__).resolve().parents[1]

DEFAULT_SCRIPTS = [
    'scripts/e2e_gis_erp_validation.py',
    'scripts/e2e_sale_workflow.py',
]


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description='Executa E2E de forma segura')
    parser.add_argument(
        '--skip-provision',
        action='store_true',
        help='Usa E2E_DATABASE_URL existente (deve ser base dedicada, não principal)',
    )
    parser.add_argument(
        '--only',
        nargs='*',
        default=DEFAULT_SCRIPTS,
        help='Scripts E2E a executar',
    )
    return parser.parse_args()


def run_e2e_script(script: str, database_url: str) -> None:
    env = os.environ.copy()
    env['DATABASE_URL'] = database_url
    env['E2E_DATABASE_URL'] = database_url
    env['APP_ENV'] = env.get('APP_ENV', 'test')
    env['DEBUG'] = 'false'
    env['PYTHONPATH'] = str(BACKEND_ROOT)
    subprocess.run(
        [sys.executable, script],
        cwd=BACKEND_ROOT,
        env=env,
        check=True,
    )


async def main() -> int:
    args = parse_args()
    created_ephemeral = False
    e2e_url = resolve_e2e_database_url()

    if args.skip_provision:
        if not e2e_url:
            print('ERRO: --skip-provision requer E2E_DATABASE_URL definido.', file=sys.stderr)
            return 1
        if is_protected_database(e2e_url):
            print(
                f"ERRO: E2E_DATABASE_URL aponta para base protegida ({e2e_url}).",
                file=sys.stderr,
            )
            return 1
    else:
        if e2e_url and not is_protected_database(e2e_url):
            print(f'Usando base E2E dedicada existente: {format_safety_summary(e2e_url)}')
        else:
            print('A criar base de dados efémera para E2E…')
            source = os.environ.get('DATABASE_URL', '')
            e2e_url = await create_ephemeral_database(source)
            created_ephemeral = True
            print(f'Base efémera criada: {format_safety_summary(e2e_url)}')

    if not e2e_url or is_protected_database(e2e_url):
        raise E2ESafetyError(
            f"URL E2E inválida ou protegida: {database_name_from_url(e2e_url) if e2e_url else '(vazia)'}"
        )

    os.environ['DATABASE_URL'] = e2e_url
    os.environ['E2E_DATABASE_URL'] = e2e_url

    try:
        for script in args.only:
            print(f'\n=== E2E: {script} ===')
            run_e2e_script(script, e2e_url)

        print('\nE2E_SAFE_COMPLETE_OK')
        return 0
    except E2ESafetyError as exc:
        print(str(exc), file=sys.stderr)
        return 1
    except subprocess.CalledProcessError as exc:
        print(f'E2E falhou: {exc}', file=sys.stderr)
        return exc.returncode or 1
    finally:
        if created_ephemeral and e2e_url:
            print(f'A eliminar base efémera {format_safety_summary(e2e_url)}…')
            await drop_ephemeral_database(e2e_url)
            print('Base efémera eliminada — base principal intacta.')


if __name__ == '__main__':
    raise SystemExit(asyncio.run(main()))
