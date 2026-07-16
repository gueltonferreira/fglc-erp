"""Sincronização do esquema PostgreSQL com os modelos ORM e Alembic."""

from __future__ import annotations

import asyncio
import logging
from pathlib import Path

from alembic import command
from alembic.config import Config
from alembic.runtime.migration import MigrationContext
from alembic.script import ScriptDirectory
from sqlalchemy import inspect
from sqlalchemy.engine import Connection

import app.models  # noqa: F401 — regista todos os mappers no Base.metadata
from app.core.config import settings
from app.core.database import Base, engine

logger = logging.getLogger(__name__)


def _backend_root() -> Path:
    return Path(__file__).resolve().parents[2]


def alembic_config() -> Config:
    root = _backend_root()
    cfg = Config(str(root / 'alembic.ini'))
    cfg.set_main_option('script_location', str(root / 'alembic'))
    cfg.set_main_option('sqlalchemy.url', settings.database_url)
    return cfg


def _upgrade_alembic_to_head(connection: Connection) -> None:
    """Executa Alembic upgrade reutilizando a ligação SQLAlchemy existente."""
    cfg = alembic_config()
    cfg.attributes['connection'] = connection
    command.upgrade(cfg, 'head')


async def _apply_pending_migrations() -> str:
    head = get_alembic_head_revision()
    logger.info('A aplicar migrations Alembic até %s…', head)
    async with engine.begin() as conn:
        await conn.run_sync(_upgrade_alembic_to_head)
    logger.info('Migrations Alembic concluídas (head=%s).', head)
    return head or ''


def run_pending_migrations() -> str:
    """Aplica todas as migrations pendentes até head (entry point síncrono)."""
    try:
        asyncio.get_running_loop()
    except RuntimeError:
        return asyncio.run(_apply_pending_migrations())
    raise RuntimeError(
        'run_pending_migrations() não pode ser chamada dentro de um event loop activo. '
        'Use await ensure_database_ready() durante o arranque da aplicação.'
    )


def get_alembic_head_revision() -> str | None:
    return ScriptDirectory.from_config(alembic_config()).get_current_head()


def get_database_revision(connection: Connection) -> str | None:
    context = MigrationContext.configure(connection)
    return context.get_current_revision()


def find_missing_orm_columns(connection: Connection) -> dict[str, list[str]]:
    """Colunas definidas no ORM mas ausentes no PostgreSQL."""
    inspector = inspect(connection)
    missing: dict[str, list[str]] = {}

    for table_name, table in Base.metadata.tables.items():
        if not inspector.has_table(table_name):
            missing[table_name] = sorted(col.name for col in table.columns)
            continue

        db_columns = {column['name'] for column in inspector.get_columns(table_name)}
        orm_columns = {column.name for column in table.columns}
        diff = sorted(orm_columns - db_columns)
        if diff:
            missing[table_name] = diff

    return missing


def verify_orm_schema_sync(connection: Connection) -> None:
    """Falha se o esquema PostgreSQL não reflectir todos os campos ORM."""
    missing = find_missing_orm_columns(connection)
    if missing:
        details = '; '.join(f'{table}: {cols}' for table, cols in missing.items())
        raise RuntimeError(
            'Esquema PostgreSQL dessincronizado dos modelos ORM. '
            f'Colunas em falta — {details}. '
            'Execute `alembic upgrade head` ou reinicie a aplicação com migrations automáticas.'
        )

    head = get_alembic_head_revision()
    current = get_database_revision(connection)
    if head and current != head:
        raise RuntimeError(
            f'Versão Alembic desactualizada: base={current}, esperada={head}. '
            'Execute `alembic upgrade head`.'
        )


def verify_lot_dimension_columns(connection: Connection) -> None:
    """Garante que os campos width/length existem antes de queries ao modelo Lot."""
    inspector = inspect(connection)
    if not inspector.has_table('lots'):
        return
    columns = {column['name'] for column in inspector.get_columns('lots')}
    required = {'width', 'length'}
    absent = required - columns
    if absent:
        raise RuntimeError(
            f'Tabela lots sem colunas de dimensão: {sorted(absent)}. '
            'Aplique a migration 022_add_lot_width_length.'
        )


async def ensure_database_ready() -> None:
    """Processo único de arranque: migrations + verificação ORM/esquema."""
    if not settings.run_migrations_on_startup:
        logger.warning('run_migrations_on_startup=false — a ignorar migrations automáticas.')
        async with engine.connect() as conn:
            await conn.run_sync(verify_orm_schema_sync)
        return

    await _apply_pending_migrations()

    async with engine.connect() as conn:
        await conn.run_sync(verify_lot_dimension_columns)
        await conn.run_sync(verify_orm_schema_sync)

    logger.info('Base de dados sincronizada com os modelos ORM.')
