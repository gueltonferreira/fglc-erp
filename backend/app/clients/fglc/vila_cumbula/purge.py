"""Remove legacy, demo and duplicate lots from Vila Cumbula — keep exactly 759 official lots.

Preserves reservations, contracts, payments and workflows only when linked to
official catalog lots (VC-Qxx-nnn). All fake/test data on legacy lots is purged.
"""

from __future__ import annotations

import asyncio
import json
import logging
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.finance_receivables import Receivable
from app.models.post_sale import PostSaleService, SaleDocumentationItem
from app.models.real_estate import Contract, Development, Lot, Payment, Receipt, Reservation
from app.models.workflow import WorkflowInstance
from app.clients.fglc.vila_cumbula.catalog import (
    DEVELOPMENT_NAME,
    catalog_keys,
    is_canonical_lot,
    load_catalog,
)

logger = logging.getLogger(__name__)

NOW = lambda: datetime.now(UTC)


async def purge_vila_cumbula_legacy(
    db: AsyncSession,
    *,
    development_name: str = DEVELOPMENT_NAME,
) -> dict:
    catalog = load_catalog()
    catalog_key_set, catalog_registries = catalog_keys(catalog)
    expected = len(catalog['lots'])

    dev = (
        await db.execute(
            select(Development).where(
                Development.name.ilike(development_name),
                Development.deleted_at.is_(None),
            )
        )
    ).scalar_one_or_none()
    if not dev:
        raise RuntimeError(f"Empreendimento '{development_name}' não encontrado")

    lots = list(
        (
            await db.execute(
                select(Lot).where(Lot.development_id == dev.id, Lot.deleted_at.is_(None))
            )
        ).scalars().all()
    )

    canonical: list[Lot] = []
    legacy: list[Lot] = []
    seen_keys: dict[tuple[str, str], Lot] = {}
    for lot in lots:
        if is_canonical_lot(lot, catalog_key_set, catalog_registries):
            key = (lot.block, lot.lot_number)
            if key in seen_keys:
                legacy.append(lot)
            else:
                seen_keys[key] = lot
                canonical.append(lot)
        else:
            legacy.append(lot)

    legacy_ids = [lot.id for lot in legacy]
    report = {
        'development_id': str(dev.id),
        'expected_lots': expected,
        'canonical_before': len(canonical),
        'legacy_to_purge': len(legacy),
        'workflows_purged': 0,
        'reservations_purged': 0,
        'contracts_purged': 0,
        'payments_purged': 0,
        'receipts_purged': 0,
        'post_sale_purged': 0,
        'documentation_purged': 0,
        'receivables_purged': 0,
        'lots_purged': 0,
    }

    if not legacy_ids:
        report['canonical_after'] = len(canonical)
        return report

    ts = NOW()

    wf_rows = (
        await db.execute(
            select(WorkflowInstance).where(
                WorkflowInstance.lot_id.in_(legacy_ids),
                WorkflowInstance.deleted_at.is_(None),
            )
        )
    ).scalars().all()
    wf_ids = [wf.id for wf in wf_rows]
    for wf in wf_rows:
        wf.deleted_at = ts
        wf.cancelled_at = ts
    report['workflows_purged'] = len(wf_rows)

    if wf_ids:
        doc_rows = (
            await db.execute(
                select(SaleDocumentationItem).where(
                    SaleDocumentationItem.workflow_instance_id.in_(wf_ids),
                    SaleDocumentationItem.deleted_at.is_(None),
                )
            )
        ).scalars().all()
        for row in doc_rows:
            row.deleted_at = ts
        report['documentation_purged'] = len(doc_rows)

    res_rows = (
        await db.execute(
            select(Reservation).where(
                Reservation.lot_id.in_(legacy_ids),
                Reservation.deleted_at.is_(None),
            )
        )
    ).scalars().all()
    for row in res_rows:
        row.status = 'cancelled'
        row.cancelled_at = ts
        row.deleted_at = ts
    report['reservations_purged'] = len(res_rows)

    contract_rows = (
        await db.execute(
            select(Contract).where(
                Contract.lot_id.in_(legacy_ids),
                Contract.deleted_at.is_(None),
            )
        )
    ).scalars().all()
    contract_ids = [c.id for c in contract_rows]
    for row in contract_rows:
        row.status = 'cancelled'
        row.cancelled_at = ts
        row.deleted_at = ts
    report['contracts_purged'] = len(contract_rows)

    if contract_ids:
        pay_rows = (
            await db.execute(
                select(Payment).where(
                    Payment.contract_id.in_(contract_ids),
                    Payment.deleted_at.is_(None),
                )
            )
        ).scalars().all()
        payment_ids = [p.id for p in pay_rows]
        for row in pay_rows:
            row.deleted_at = ts
        report['payments_purged'] = len(pay_rows)

        if payment_ids:
            rcpt_rows = (
                await db.execute(
                    select(Receipt).where(
                        Receipt.payment_id.in_(payment_ids),
                        Receipt.deleted_at.is_(None),
                    )
                )
            ).scalars().all()
            for row in rcpt_rows:
                row.deleted_at = ts
            report['receipts_purged'] = len(rcpt_rows)

    ps_rows = (
        await db.execute(
            select(PostSaleService).where(
                PostSaleService.lot_id.in_(legacy_ids),
                PostSaleService.deleted_at.is_(None),
            )
        )
    ).scalars().all()
    for row in ps_rows:
        row.deleted_at = ts
    report['post_sale_purged'] = len(ps_rows)

    recv_rows = (
        await db.execute(
            select(Receivable).where(
                Receivable.lot_id.in_(legacy_ids),
                Receivable.deleted_at.is_(None),
            )
        )
    ).scalars().all()
    for row in recv_rows:
        row.deleted_at = ts
    report['receivables_purged'] = len(recv_rows)

    for lot in legacy:
        lot.deleted_at = ts
    report['lots_purged'] = len(legacy)

    await db.flush()

    remaining = list(
        (
            await db.execute(
                select(Lot).where(Lot.development_id == dev.id, Lot.deleted_at.is_(None))
            )
        ).scalars().all()
    )
    report['canonical_after'] = len(remaining)

    if len(remaining) != expected:
        logger.warning(
            'Vila Cumbula: esperados %s lotes oficiais, encontrados %s após purge',
            expected,
            len(remaining),
        )

    logger.info('Vila Cumbula legacy purge: %s', report)
    return report


async def ensure_vila_cumbula_production(db: AsyncSession) -> dict:
    """Garante apenas 759 lotes oficiais — purge idempotente."""
    catalog = load_catalog()
    expected = len(catalog['lots'])

    dev = (
        await db.execute(
            select(Development).where(
                Development.name.ilike(DEVELOPMENT_NAME),
                Development.deleted_at.is_(None),
            )
        )
    ).scalar_one_or_none()
    if not dev:
        return {'skipped': True, 'reason': 'development_not_found'}

    active = (
        await db.execute(
            select(Lot).where(Lot.development_id == dev.id, Lot.deleted_at.is_(None))
        )
    ).scalars().all()
    catalog_key_set, catalog_registries = catalog_keys(catalog)
    canonical_count = sum(
        1 for lot in active if is_canonical_lot(lot, catalog_key_set, catalog_registries)
    )
    legacy_count = len(active) - canonical_count

    if legacy_count == 0 and canonical_count == expected:
        return {'skipped': True, 'canonical_lots': canonical_count}

    purge_report = await purge_vila_cumbula_legacy(db)
    return {'purged': True, **purge_report}


def main() -> None:
    from app.core.database import AsyncSessionLocal

    async def run() -> None:
        async with AsyncSessionLocal() as db:
            report = await purge_vila_cumbula_legacy(db)
            await db.commit()
            print(json.dumps(report, indent=2, default=str))

    asyncio.run(run())


if __name__ == '__main__':
    main()
