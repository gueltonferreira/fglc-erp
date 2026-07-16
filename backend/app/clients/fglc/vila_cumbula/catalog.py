"""Catálogo oficial Vila Cumbula — fonte única para purge e sincronização GIS."""

from __future__ import annotations

import json

from app.clients.fglc.paths import REPO_ROOT

CATALOG_PATH = REPO_ROOT / 'frontend' / 'public' / 'cartography' / 'vila-cumbula' / 'lots-catalog.json'
LOTS_PER_BLOCK = 30
DEVELOPMENT_NAME = 'Vila Cumbula'
EXPECTED_LOT_COUNT = 759


def load_catalog() -> dict:
    if not CATALOG_PATH.exists():
        raise FileNotFoundError(f'Catálogo em falta: {CATALOG_PATH}')
    catalog = json.loads(CATALOG_PATH.read_text(encoding='utf-8'))
    if len(catalog.get('lots', [])) != EXPECTED_LOT_COUNT:
        raise ValueError(
            f'Catálogo deve ter {EXPECTED_LOT_COUNT} lotes, encontrados {len(catalog.get("lots", []))}'
        )
    return catalog


def catalog_keys(catalog: dict) -> tuple[set[tuple[str, str]], set[str]]:
    keys: set[tuple[str, str]] = set()
    registries: set[str] = set()
    for item in catalog['lots']:
        block_num = (item['lot'] - 1) // LOTS_PER_BLOCK + 1
        seq = (item['lot'] - 1) % LOTS_PER_BLOCK + 1
        block = item.get('block') or f'Q{block_num:02d}'
        lot_number = f'{seq:03d}'
        keys.add((block, lot_number))
        registries.add(f'VC-{block}-{lot_number}')
    return keys, registries


def is_canonical_lot(lot, catalog_keys: set[tuple[str, str]], registries: set[str]) -> bool:
    if not lot.block or not lot.lot_number:
        return False
    if lot.registry_number not in registries:
        return False
    return (lot.block, lot.lot_number) in catalog_keys
