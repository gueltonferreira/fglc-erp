"""Prevent soft-delete collisions and legacy global UNIQUE regressions."""

from __future__ import annotations

from pathlib import Path
from uuid import uuid4

import pytest
from sqlalchemy import text

from app.core.database import AsyncSessionLocal
from app.core.sequence import allocate_next_code, allocate_yearly_code
from app.platform.tenancy.context import tenant_context
from app.platform.tenancy.service import ensure_default_tenant, tenant_to_context
from app.schemas.client import ClientCreate
from app.services.client_service import ClientService

_APP_ROOT = Path(__file__).resolve().parents[1] / 'app'
_SEQUENCE_MODULE = _APP_ROOT / 'core' / 'sequence.py'


@pytest.mark.asyncio
async def test_allocate_next_code_skips_soft_deleted_numbers():
    async with AsyncSessionLocal() as db:
        tenant = await ensure_default_tenant(db)
        await db.commit()
    with tenant_context(tenant_to_context(tenant)):
        async with AsyncSessionLocal() as db:
            first = await ClientService.create(
                db, ClientCreate(full_name=f'Seq A {uuid4().hex[:6]}', phone='+258840000010')
            )
            first_number = first.client_number
            await ClientService.soft_delete(db, first)
            await db.flush()
            second = await ClientService.create(
                db, ClientCreate(full_name=f'Seq B {uuid4().hex[:6]}', phone='+258840000011')
            )
            await db.commit()
            assert second.client_number != first_number
            assert await ClientService.number_taken(db, first_number) is True
            await ClientService.soft_delete(db, second)
            await db.commit()


@pytest.mark.asyncio
async def test_manual_client_number_detects_soft_deleted_conflict():
    async with AsyncSessionLocal() as db:
        tenant = await ensure_default_tenant(db)
        await db.commit()
    with tenant_context(tenant_to_context(tenant)):
        async with AsyncSessionLocal() as db:
            number = await allocate_next_code(
                db,
                table='clients',
                column='client_number',
                regex=r'^CLI-([0-9]+)$',
                format_spec='CLI-{n:04d}',
                lock_key=41001,
            )
            created = await ClientService.create(
                db,
                ClientCreate(full_name='Soft Unique', phone='+258840000012', client_number=number),
            )
            await ClientService.soft_delete(db, created)
            await db.flush()
            assert await ClientService.number_taken(db, number) is True
            assert await ClientService.get_by_number(db, number) is None
            await db.commit()


@pytest.mark.asyncio
async def test_allocate_yearly_code_format():
    async with AsyncSessionLocal() as db:
        code = await allocate_yearly_code(
            db,
            table='contracts',
            column='contract_number',
            code_prefix='CT',
            lock_namespace=1,
        )
        assert code.startswith('CT-')
        parts = code.split('-')
        assert len(parts) == 3
        assert parts[2].isdigit()
        await db.rollback()


@pytest.mark.asyncio
async def test_legacy_global_unique_constraints_are_absent():
    async with AsyncSessionLocal() as db:
        for name in ('uq_clients_client_number', 'uq_developments_code'):
            exists = (
                await db.execute(
                    text('SELECT 1 FROM pg_constraint WHERE conname = :n'),
                    {'n': name},
                )
            ).scalar_one_or_none()
            assert exists is None, f'{name} must be dropped for tenant-scoped uniqueness'


def test_sequence_allocation_is_centralized():
    """Architectural guard: no inline advisory-lock + regexp allocation outside sequence.py."""
    offenders: list[str] = []
    for path in _APP_ROOT.rglob('*.py'):
        if path.resolve() == _SEQUENCE_MODULE.resolve():
            continue
        src = path.read_text(encoding='utf-8')
        if 'pg_advisory_xact_lock' in src and 'regexp_replace' in src:
            offenders.append(str(path.relative_to(_APP_ROOT.parent)))
    assert offenders == [], (
        'Business-number allocation must go through app.core.sequence; '
        f'inline allocators found: {offenders}'
    )


def test_no_count_based_business_number_allocators():
    """Architectural guard: COUNT(*) must never allocate CLI/LEAD/CT/etc. business numbers."""
    markers = (
        "f'CLI-",
        'f"CLI-',
        "f'LEAD-",
        "f'CT-",
        "f'PG-",
        "f'RC-",
        "f'RES-",
        "f'APR-",
        "f'RCV-",
        "f'SV-",
        "f'CB-",
        "f'RS-",
    )
    offenders: list[str] = []
    for path in _APP_ROOT.rglob('*.py'):
        if path.resolve() == _SEQUENCE_MODULE.resolve():
            continue
        src = path.read_text(encoding='utf-8')
        if 'func.count()' not in src and 'COUNT(*)' not in src and 'func.count(' not in src:
            continue
        if '_next_' not in src and 'next_' not in src:
            continue
        if any(m in src for m in markers) and 'allocate_next_code' not in src and 'allocate_yearly_code' not in src:
            offenders.append(str(path.relative_to(_APP_ROOT.parent)))
    assert offenders == [], f'COUNT-based number allocators found: {offenders}'
