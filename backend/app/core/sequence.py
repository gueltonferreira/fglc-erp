"""Transactional sequential code allocation — single source of truth.

Always uses MAX(suffix) across *all* rows (including soft-deleted) under an
advisory lock. NEVER allocate with COUNT(*) — soft-deleted rows remain unique
and COUNT-based schemes collide in production.

All business-number generators in the ERP must call these helpers. Inline
``pg_advisory_xact_lock`` + ``regexp_replace`` allocation outside this module
is an architecture violation (enforced by tests).
"""

from __future__ import annotations

import re
from datetime import UTC, datetime

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

# Identifiers only — prevents SQL injection via table/column names.
_SAFE_IDENT = re.compile(r'^[a-z_][a-z0-9_]*$')
_ALLOWED_TABLES = frozenset(
    {
        'clients',
        'leads',
        'reservations',
        'contracts',
        'payments',
        'receipts',
        'workflow_instances',
        'approval_requests',
        'post_sale_services',
        'post_sale_charges',
        'post_sale_receipts',
        'receivables',
        'finance_tasks',
    }
)


async def allocate_next_code(
    db: AsyncSession,
    *,
    table: str,
    column: str,
    regex: str,
    format_spec: str,
    lock_key: int,
) -> str:
    """Return the next code for ``format_spec`` formatted with ``n=max+1``.

    ``regex`` must capture the numeric suffix in group 1 (PostgreSQL).
    ``format_spec`` is a Python format string with ``{n}`` (zero-padded by caller).
    """
    if table not in _ALLOWED_TABLES or not _SAFE_IDENT.match(column):
        raise ValueError(f'Unsafe sequence target: {table}.{column}')

    await db.execute(text('SELECT pg_advisory_xact_lock(:key)'), {'key': int(lock_key)})
    max_seq = (
        await db.execute(
            text(
                f"""
                SELECT COALESCE(
                    MAX(CAST(regexp_replace({column}, :regex, '\\1') AS INTEGER)),
                    0
                )
                FROM {table}
                WHERE {column} ~ :regex
                """
            ),
            {'regex': regex},
        )
    ).scalar_one()
    return format_spec.format(n=int(max_seq) + 1)


async def allocate_yearly_code(
    db: AsyncSession,
    *,
    table: str,
    column: str,
    code_prefix: str,
    lock_namespace: int,
    width: int = 4,
) -> str:
    """Allocate ``PREFIX-YYYY-NNNN`` codes (e.g. CT-2026-0001)."""
    year = datetime.now(UTC).year
    pad = f'0{width}d'
    return await allocate_next_code(
        db,
        table=table,
        column=column,
        regex=rf'^{re.escape(code_prefix)}-{year}-([0-9]+)$',
        format_spec=f'{code_prefix}-{year}-{{n:{pad}}}',
        lock_key=int(f'{lock_namespace}{year}'),
    )
