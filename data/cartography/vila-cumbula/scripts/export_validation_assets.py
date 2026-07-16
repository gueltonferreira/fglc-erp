#!/usr/bin/env python3
"""Fase 1.5 — extracção de células de lote e exportação para validação cartográfica."""

from __future__ import annotations

import json
import math
import re
import shutil
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
WORK = ROOT / "work"
OUTPUT = ROOT / "output"
PUBLIC = Path(__file__).resolve().parents[4] / "frontend" / "public" / "cartography" / "vila-cumbula"

MAP_X0, MAP_X1 = 0.08, 0.92
MAP_Y0, MAP_Y1 = 0.10, 0.82
MIN_LOT_AREA = 180
MAX_LOT_AREA = 45_000
MIN_ASPECT = 0.22
MAX_ASPECT = 4.8


@dataclass
class Georef:
    a: float
    b: float
    tx: float
    c: float
    d: float
    ty: float

    @classmethod
    def from_json(cls, path: Path) -> Georef:
        data = json.loads(path.read_text(encoding="utf-8"))
        e = data["affine_pixel_to_utm"]["easting"]
        n = data["affine_pixel_to_utm"]["northing"]
        return cls(e["a"], e["b"], e["tx"], n["c"], n["d"], n["ty"])

    def utm_to_px(self, easting: float, northing: float) -> tuple[float, float]:
        det = self.a * self.d - self.b * self.c
        dx = easting - self.tx
        dy = northing - self.ty
        px = (self.d * dx - self.b * dy) / det
        py = (-self.c * dx + self.a * dy) / det
        return px, py


from scipy.ndimage import label as ndimage_label


def label_components(mask: np.ndarray) -> tuple[np.ndarray, int]:
    labeled, n = ndimage_label(mask)
    return labeled, int(n)


def extract_label_text(gray: np.ndarray, x0: int, y0: int, x1: int, y1: int) -> str | None:
    """Heurística leve para dígitos no centro do talhão (sem OCR externo)."""
    h, w = gray.shape
    bw = max(2, (x1 - x0) // 6)
    bh = max(2, (y1 - y0) // 6)
    cx, cy = (x0 + x1) // 2, (y0 + y1) // 2
    crop = gray[max(0, cy - bh) : min(h, cy + bh), max(0, cx - bw) : min(w, cx + bw)]
    if crop.size == 0:
        return None
    binary = crop < 120
    if binary.sum() < 8:
        return None
    # Contagem de componentes horizontais como proxy de comprimento do número
    cols = binary.sum(axis=0)
    active = cols > 0
    if active.sum() < 2:
        return None
    # Sem OCR fiável: devolve marcador para validação visual no clique
    return None


def extract_lot_cells(gray_path: Path, binary_path: Path) -> list[dict]:
    gray = np.array(Image.open(gray_path).convert("L"))
    binary = np.array(Image.open(binary_path).convert("L"))
    h, w = binary.shape

    x0, x1 = int(w * MAP_X0), int(w * MAP_X1)
    y0, y1 = int(h * MAP_Y0), int(h * MAP_Y1)

    crop = binary[y0:y1, x0:x1]
    # Reduzir 2× para acelerar rotulagem de componentes (bbox re-escalado depois)
    small = np.array(Image.fromarray(crop).resize((crop.shape[1] // 2, crop.shape[0] // 2), Image.Resampling.NEAREST))
    interior = small > 128
    labels, n = label_components(interior)

    scale = 2
    min_area = MIN_LOT_AREA // (scale * scale)
    max_area = MAX_LOT_AREA // (scale * scale)
    lots: list[dict] = []
    lot_id = 0
    for label in range(1, n + 1):
        ys, xs = np.where(labels == label)
        if ys.size == 0:
            continue
        area = int(ys.size)
        if area < min_area or area > max_area:
            continue

        minx, maxx = int(xs.min()) * scale, int(xs.max()) * scale
        miny, maxy = int(ys.min()) * scale, int(ys.max()) * scale
        bw, bh = maxx - minx + 1, maxy - miny + 1
        aspect = bw / bh if bh else 0
        if aspect < MIN_ASPECT or aspect > MAX_ASPECT:
            continue
        if minx <= 2 or miny <= 2 or maxx >= (x1 - x0) - 3 or maxy >= (y1 - y0) - 3:
            continue

        gx0, gy0 = x0 + minx, y0 + miny
        gx1, gy1 = x0 + maxx, y0 + maxy
        cx, cy = (gx0 + gx1) / 2, (gy0 + gy1) / 2

        lw, lh = max(4, bw // 3), max(4, bh // 3)
        lx0 = int(cx - lw / 2)
        ly0 = int(cy - lh / 2)
        lx1 = int(cx + lw / 2)
        ly1 = int(cy + lh / 2)

        lot_id += 1
        lots.append(
            {
                "id": f"cell-{lot_id:04d}",
                "bbox_px": [gx0, gy0, gx1, gy1],
                "centroid_px": [round(cx, 1), round(cy, 1)],
                "label_region_px": [lx0, ly0, lx1, ly1],
                "area_px": area * scale * scale,
                "label": extract_label_text(gray, lx0, ly0, lx1, ly1),
            }
        )

    return lots


def utm_path_to_pixel(d: str, georef: Georef) -> str:
    def repl_pair(m: re.Match[str]) -> str:
        e = float(m.group(1))
        n = float(m.group(2))
        px, py = georef.utm_to_px(e, n)
        return f"{px:.2f} {py:.2f}"

    return re.sub(r"([-+]?\d+\.?\d*)\s+([-+]?\d+\.?\d*)", repl_pair, d)


def convert_svg_to_pixel_space(svg_in: Path, georef: Georef, svg_out: Path) -> dict[str, int]:
    tree = ET.parse(svg_in)
    root = tree.getroot()
    ns = {"svg": "http://www.w3.org/2000/svg"}
    ET.register_namespace("", "http://www.w3.org/2000/svg")

    w = int(json.loads((OUTPUT / "vila-cumbula.qa-report.json").read_text())["stats"]["image_pixels"][0])
    h = int(json.loads((OUTPUT / "vila-cumbula.qa-report.json").read_text())["stats"]["image_pixels"][1])

    root.set("viewBox", f"0 0 {w} {h}")
    root.set("width", str(w))
    root.set("height", str(h))
    root.set("data-crs", "pixel")
    root.attrib.pop("{http://www.w3.org/2000/svg}data-source", None)

    counts: dict[str, int] = {}
    for g in root.findall("{http://www.w3.org/2000/svg}g"):
        layer_id = g.get("id", "")
        count = 0
        for path in g.findall("{http://www.w3.org/2000/svg}path"):
            d = path.get("d")
            if d:
                path.set("d", utm_path_to_pixel(d, georef))
                count += 1
        counts[layer_id] = count

    tree.write(svg_out, encoding="utf-8", xml_declaration=True)
    return counts


def export_public_assets(lots: list[dict]) -> None:
    PUBLIC.mkdir(parents=True, exist_ok=True)

    files = {
        "raster.png": WORK / "vila-cumbula-raster.png",
        "planta.svg": OUTPUT / "vila-cumbula.planta.svg",
        "georef.json": OUTPUT / "vila-cumbula.georef.json",
        "layers.json": OUTPUT / "vila-cumbula.layers.json",
        "lot-cells.json": OUTPUT / "vila-cumbula.lot-cells.json",
        "source.pdf": ROOT / "source" / "vila-cumbula-planta-oficial.pdf",
    }
    for name, src in files.items():
        if src.exists():
            shutil.copy2(src, PUBLIC / name)

    layer_meta = json.loads((OUTPUT / "vila-cumbula.layers.json").read_text(encoding="utf-8"))
    layer_counts = {layer["id"]: layer["feature_count"] for layer in layer_meta.get("layers", [])}

    manifest = {
        "development": "Vila Cumbula",
        "phase": "1.5",
        "crs_display": "pixel",
        "crs_source": "EPSG:32737",
        "image_size": [
            json.loads((OUTPUT / "vila-cumbula.qa-report.json").read_text())["stats"]["image_pixels"][0],
            json.loads((OUTPUT / "vila-cumbula.qa-report.json").read_text())["stats"]["image_pixels"][1],
        ],
        "layers": layer_counts,
        "lot_cells": len(lots),
        "assets": list(files.keys()),
    }
    (PUBLIC / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    (OUTPUT / "vila-cumbula.validation-manifest.json").write_text(
        json.dumps(manifest, indent=2), encoding="utf-8"
    )


def main() -> None:
    gray_path = WORK / "vila-cumbula-raster.png"
    binary_path = WORK / "vila-cumbula-binary.png"

    lots = extract_lot_cells(gray_path, binary_path)
    (OUTPUT / "vila-cumbula.lot-cells.json").write_text(
        json.dumps({"count": len(lots), "cells": lots}, indent=2),
        encoding="utf-8",
    )

    export_public_assets(lots)
    print(json.dumps({"lot_cells": len(lots), "public": str(PUBLIC)}, indent=2))


if __name__ == "__main__":
    main()
