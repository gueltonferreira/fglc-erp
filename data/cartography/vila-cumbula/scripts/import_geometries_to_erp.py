#!/usr/bin/env python3
"""Fase 2 — importa geometrias validadas (Fase 1.5) para lot.id no ERP.

Gera GeoJSON com lot_id UUID e polígonos UTM a partir do catálogo auditado.
Pode aplicar directamente à base de dados ou exportar ficheiro para importação UI.

Uso:
  backend/.venv/bin/python data/cartography/vila-cumbula/scripts/import_geometries_to_erp.py
  backend/.venv/bin/python data/cartography/vila-cumbula/scripts/import_geometries_to_erp.py --apply
"""

from __future__ import annotations

import argparse
import asyncio
import json
import re
import sys
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "output"
PUBLIC_CATALOG = (
    Path(__file__).resolve().parents[4]
    / "frontend"
    / "public"
    / "cartography"
    / "vila-cumbula"
    / "lots-catalog.json"
)

LOTS_PER_BLOCK = 30


def load_georef() -> dict:
    path = OUTPUT / "vila-cumbula.georef.json"
    return json.loads(path.read_text(encoding="utf-8"))


def px_to_utm(px: float, py: float, georef: dict) -> tuple[float, float]:
    e = georef["affine_pixel_to_utm"]["easting"]
    n = georef["affine_pixel_to_utm"]["northing"]
    easting = e["a"] * px + e["b"] * py + e["tx"]
    northing = n["c"] * px + n["d"] * py + n["ty"]
    return round(easting, 3), round(northing, 3)


def bbox_to_polygon(bbox_px: list[float], georef: dict) -> list[list[float]]:
    x0, y0, x1, y1 = bbox_px
    corners = [(x0, y0), (x1, y0), (x1, y1), (x0, y1), (x0, y0)]
    return [list(px_to_utm(px, py, georef)) for px, py in corners]


def catalog_lot_number(catalog_lot: int) -> tuple[str, str]:
    block_num = (catalog_lot - 1) // LOTS_PER_BLOCK + 1
    seq = (catalog_lot - 1) % LOTS_PER_BLOCK + 1
    return f"Q{block_num:02d}", f"{seq:03d}"


def build_feature_collection(catalog: dict, georef: dict) -> dict:
    features = []
    for entry in catalog["lots"]:
        block, lot_number = catalog_lot_number(entry["lot"])
        ring = bbox_to_polygon(entry["bbox_px"], georef)
        features.append(
            {
                "type": "Feature",
                "properties": {
                    "catalog_lot": entry["lot"],
                    "block": block,
                    "lot_number": lot_number,
                    "cell_id": entry["cell_id"],
                },
                "geometry": {"type": "Polygon", "coordinates": [ring]},
            }
        )
    return {"type": "FeatureCollection", "features": features}


async def apply_to_database(development_name: str, feature_collection: dict) -> dict:
    from sqlalchemy import select

    from app.core.database import AsyncSessionLocal
    from app.models.real_estate import Development, Lot
    from app.modules.gis.services.gis_import_service import GisImportService

    async with AsyncSessionLocal() as db:
        dev_result = await db.execute(
            select(Development).where(
                Development.name.ilike(development_name),
                Development.deleted_at.is_(None),
            )
        )
        development = dev_result.scalar_one_or_none()
        if not development:
            raise RuntimeError(f"Empreendimento '{development_name}' não encontrado")

        lots_result = await db.execute(
            select(Lot).where(Lot.development_id == development.id, Lot.deleted_at.is_(None))
        )
        erp_lots = list(lots_result.scalars().all())
        by_block_num: dict[tuple[str, str], Lot] = {}
        for lot in erp_lots:
            if lot.block and lot.lot_number:
                by_block_num[(lot.block, lot.lot_number)] = lot

        enriched = {"type": "FeatureCollection", "features": []}
        missing = []
        for feature in feature_collection["features"]:
            props = feature["properties"]
            key = (props["block"], props["lot_number"])
            lot = by_block_num.get(key)
            if not lot:
                missing.append(key)
                continue
            props = {**props, "lot_id": str(lot.id)}
            enriched["features"].append({**feature, "properties": props})

        report = await GisImportService.import_geojson(
            db,
            development_id=development.id,
            feature_collection=enriched,
        )
        await db.commit()
        return {
            "development_id": str(development.id),
            "matched": report["updated"],
            "missing_keys": missing[:20],
            "missing_count": len(missing),
            "report": report,
        }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--apply", action="store_true", help="Aplicar à base de dados")
    parser.add_argument("--development", default="Vila Cumbula")
    args = parser.parse_args()

    catalog_path = PUBLIC_CATALOG if PUBLIC_CATALOG.exists() else OUTPUT / "vila-cumbula.lots-catalog.json"
    catalog = json.loads(catalog_path.read_text(encoding="utf-8"))
    georef = load_georef()
    fc = build_feature_collection(catalog, georef)

    out_path = OUTPUT / "vila-cumbula-lots.geojson"
    out_path.write_text(json.dumps(fc, indent=2), encoding="utf-8")
    print(json.dumps({"features": len(fc["features"]), "geojson": str(out_path)}, indent=2))

    if args.apply:
        result = asyncio.run(apply_to_database(args.development, fc))
        print(json.dumps(result, indent=2, default=str))
        if result.get("missing_count", 0) > 0:
            sys.exit(1)


if __name__ == "__main__":
    main()
