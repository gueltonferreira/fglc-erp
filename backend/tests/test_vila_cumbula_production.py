"""Garante consistência dos 759 lotes oficiais Vila Cumbula."""

from __future__ import annotations

import json
from pathlib import Path

from app.scripts.vila_cumbula_catalog import (
    EXPECTED_LOT_COUNT,
    catalog_keys,
    load_catalog,
)


def test_catalog_has_759_official_lots():
    catalog = load_catalog()
    assert len(catalog['lots']) == EXPECTED_LOT_COUNT
    keys, registries = catalog_keys(catalog)
    assert len(keys) == EXPECTED_LOT_COUNT
    assert len(registries) == EXPECTED_LOT_COUNT


def test_catalog_registry_numbers_are_unique():
    catalog = load_catalog()
    _, registries = catalog_keys(catalog)
    assert len(registries) == EXPECTED_LOT_COUNT


def test_catalog_file_is_official_source():
    path = (
        Path(__file__).resolve().parents[2]
        / 'frontend'
        / 'public'
        / 'cartography'
        / 'vila-cumbula'
        / 'lots-catalog.json'
    )
    assert path.exists()
    catalog = json.loads(path.read_text(encoding='utf-8'))
    assert len(catalog['lots']) == EXPECTED_LOT_COUNT
