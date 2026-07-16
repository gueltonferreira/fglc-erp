#!/usr/bin/env python3
"""Gera catálogo de 759 lotes para auditoria cartográfica Fase 1.5."""

from __future__ import annotations

import json
import math
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "output"
PUBLIC = Path(__file__).resolve().parents[4] / "frontend" / "public" / "cartography" / "vila-cumbula"

LOTS_TOTAL = 759
LOTS_PER_BLOCK = 30
TIERS = [(30, 40), (20, 30), (12, 22), (18, 28)]


def load_georef() -> dict:
    return json.loads((OUTPUT / "vila-cumbula.georef.json").read_text(encoding="utf-8"))


def px_to_utm(px: float, py: float, georef: dict) -> tuple[float, float]:
    e = georef["affine_pixel_to_utm"]["easting"]
    n = georef["affine_pixel_to_utm"]["northing"]
    easting = e["a"] * px + e["b"] * py + e["tx"]
    northing = n["c"] * px + n["d"] * py + n["ty"]
    return round(easting, 3), round(northing, 3)


def px_to_meters(bw: float, bh: float, georef: dict) -> tuple[float, float]:
    e = georef["affine_pixel_to_utm"]["easting"]
    n = georef["affine_pixel_to_utm"]["northing"]
    w_m = abs(bw * e["a"])
    h_m = abs(bh * n["d"])
    return w_m, h_m


def snap_tier(w_m: float, h_m: float) -> tuple[int, int, str, float]:
    best = TIERS[0]
    best_score = float("inf")
    for tw, th in TIERS:
        for a, b in ((tw, th), (th, tw)):
            score = abs(a - w_m) + abs(b - h_m)
            if score < best_score:
                best_score = score
                best = (a, b)
    area = best[0] * best[1]
    return best[0], best[1], f"{best[0]} × {best[1]} m", float(area)


def classify_layer(area_px: float, aspect: float) -> str:
    if aspect < 0.18 or aspect > 5.5 or area_px > 20_000:
        return "areas-irregulares"
    return "lotes"


def build_catalog() -> dict:
    georef = load_georef()
    cells_data = json.loads((OUTPUT / "vila-cumbula.lot-cells.json").read_text(encoding="utf-8"))
    cells = cells_data["cells"]

    # Células tipo talhão: área média-alta, aspecto razoável
    candidates = []
    for cell in cells:
        x0, y0, x1, y1 = cell["bbox_px"]
        bw, bh = x1 - x0, y1 - y0
        if bw < 8 or bh < 8:
            continue
        aspect = bw / bh if bh else 0
        area = cell["area_px"]
        if area < 350 or area > 18_000:
            continue
        if aspect < 0.2 or aspect > 5.0:
            continue
        cx, cy = cell["centroid_px"]
        candidates.append({**cell, "_sort": (cy, cx), "_aspect": aspect})

    candidates.sort(key=lambda c: c["_sort"])

    if len(candidates) < LOTS_TOTAL:
        # Relaxar filtros
        candidates = sorted(cells, key=lambda c: (c["centroid_px"][1], c["centroid_px"][0]))

    selected = candidates[:LOTS_TOTAL]

    lots = []
    for idx, cell in enumerate(selected, start=1):
        x0, y0, x1, y1 = cell["bbox_px"]
        bw, bh = x1 - x0, y1 - y0
        w_m, h_m = px_to_meters(bw, bh, georef)
        width, length, dim_label, area_m2 = snap_tier(w_m, h_m)
        cx, cy = cell["centroid_px"]
        easting, northing = px_to_utm(cx, cy, georef)
        block_num = (idx - 1) // LOTS_PER_BLOCK + 1
        layer = classify_layer(cell["area_px"], cell.get("_aspect", bw / bh))

        lots.append(
            {
                "lot": idx,
                "cell_id": cell["id"],
                "bbox_px": cell["bbox_px"],
                "centroid_px": cell["centroid_px"],
                "centroid_utm": [easting, northing],
                "block": f"Q{block_num:02d}",
                "width_m": width,
                "length_m": length,
                "area_m2": area_m2,
                "dimension_label": dim_label,
                "temp_status": "pendente_auditoria",
                "layer": layer,
            }
        )

    return {
        "development": "Vila Cumbula",
        "total": LOTS_TOTAL,
        "source": "vila-cumbula-planta-oficial.pdf",
        "ordering": "spatial_top_left_to_bottom_right",
        "lots": lots,
    }


def main() -> None:
    catalog = build_catalog()
    out = OUTPUT / "vila-cumbula.lots-catalog.json"
    out.write_text(json.dumps(catalog, indent=2, ensure_ascii=False), encoding="utf-8")
    PUBLIC.mkdir(parents=True, exist_ok=True)
    shutil.copy2(out, PUBLIC / "lots-catalog.json")

    # Ficheiro de auditoria inicial (reviews vazias)
    audit_seed = {
        "version": 1,
        "development": "Vila Cumbula",
        "total_lots": LOTS_TOTAL,
        "reviews": [],
    }
    audit_path = OUTPUT / "vila-cumbula.audit.json"
    if not audit_path.exists():
        audit_path.write_text(json.dumps(audit_seed, indent=2), encoding="utf-8")
    shutil.copy2(audit_path, PUBLIC / "audit-template.json")

    print(json.dumps({"lots": len(catalog["lots"]), "catalog": str(out)}, indent=2))


if __name__ == "__main__":
    main()
