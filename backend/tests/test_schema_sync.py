"""Integração: esquema PostgreSQL sincronizado com modelos ORM e Alembic head."""

import pytest
from sqlalchemy import inspect, select

from app.core.database import AsyncSessionLocal, engine
from app.core.schema_sync import (
    find_missing_orm_columns,
    get_alembic_head_revision,
    get_database_revision,
    run_pending_migrations,
    verify_lot_dimension_columns,
    verify_orm_schema_sync,
)
from app.models.real_estate import Lot


@pytest.fixture(scope='module', autouse=True)
def apply_migrations():
    run_pending_migrations()


@pytest.mark.asyncio
async def test_alembic_revision_matches_head():
    head = get_alembic_head_revision()
    assert head is not None

    async with engine.connect() as conn:
        current = await conn.run_sync(get_database_revision)

    assert current == head


@pytest.mark.asyncio
async def test_orm_columns_exist_in_postgresql():
    async with engine.connect() as conn:
        missing = await conn.run_sync(find_missing_orm_columns)
        await conn.run_sync(verify_orm_schema_sync)

    assert missing == {}


@pytest.mark.asyncio
async def test_lots_width_length_columns_exist():
    async with engine.connect() as conn:
        await conn.run_sync(verify_lot_dimension_columns)

        def _columns(connection):
            inspector = inspect(connection)
            names = {column['name'] for column in inspector.get_columns('lots')}
            assert 'width' in names
            assert 'length' in names

        await conn.run_sync(_columns)


@pytest.mark.asyncio
async def test_lot_query_uses_dimension_columns_without_error():
    async with AsyncSessionLocal() as session:
        result = await session.execute(select(Lot.id, Lot.width, Lot.length, Lot.area).limit(1))
        row = result.first()
        assert row is None or row.width is None or row.length is None or row.area is not None


def test_health_starts_after_schema_sync(client):
    response = client.get('/health')
    assert response.status_code == 200
    assert response.json()['status'] == 'healthy'
