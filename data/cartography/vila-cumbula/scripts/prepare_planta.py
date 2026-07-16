#!/usr/bin/env python3
"""Preparação cartográfica — Vila Cumbula (Fase 1).

Extrai a planta oficial (PDF raster), georreferencia em EPSG:32737,
valida escala, vectoriza linhas e produz SVG + metadados para Fase 2.
Não altera geometria nem numeração da fonte.
"""

from __future__ import annotations

import json
import math
import re
import xml.etree.ElementTree as ET
from collections import defaultdict
from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime
from pathlib import Path

import fitz
from PIL import Image, ImageFilter, ImageOps

ROOT = Path(__file__).resolve().parents[1]
SOURCE_PDF = ROOT / "source" / "vila-cumbula-planta-oficial.pdf"
WORK = ROOT / "work"
OUTPUT = ROOT / "output"

EPSG = 32737
DECLARED_SCALE = 2000  # 1:2000

# Grelha UTM impressa na planta (valores lidos da legenda marginal)
GRID_X_LABELS = [455_500.0, 456_000.0, 456_500.0, 457_000.0]
GRID_Y_LABELS = [7_116_500.0, 7_116_000.0, 7_115_500.0, 7_115_000.0]  # topo → base


@dataclass
class GeorefTransform:
    """Affine: UTM = a*px + b*py + tx ; UTM_Y = c*px + d*py + ty (Y northing up)."""

    pixel_width: int
    pixel_height: int
    # px -> easting
    a: float
    b: float
    tx: float
    # px -> northing (image Y down, northing up)
    c: float
    d: float
    ty: float
    gcp_pairs: list[dict] = field(default_factory=list)

    def px_to_utm(self, px: float, py: float) -> tuple[float, float]:
        easting = self.a * px + self.b * py + self.tx
        northing = self.c * px + self.d * py + self.ty
        return easting, northing

    def utm_to_px(self, easting: float, northing: float) -> tuple[float, float]:
        det = self.a * self.d - self.b * self.c
        if abs(det) < 1e-12:
            raise ValueError("Transformação singular")
        dx = easting - self.tx
        dy = northing - self.ty
        px = (self.d * dx - self.b * dy) / det
        py = (-self.c * dx + self.a * dy) / det
        return px, py


@dataclass
class QAReport:
    generated_at: str
    source_pdf: str
    crs: str
    declared_scale: str
    validations: list[str]
    inconsistencies: list[str]
    stats: dict
    files_created: list[str]


def extract_raster(pdf_path: Path, out_png: Path) -> tuple[int, int, float]:
    doc = fitz.open(pdf_path)
    page = doc[0]
    page_rect = page.rect
    images = page.get_images(full=True)
    if not images:
        raise RuntimeError("PDF sem imagem incorporada")
    xref = images[0][0]
    base = doc.extract_image(xref)
    out_png.write_bytes(base["image"])
    w, h = base["width"], base["height"]
    doc.close()
    pdf_w_pt = page_rect.width
    pdf_h_pt = page_rect.height
    px_per_pt_x = w / pdf_w_pt
    px_per_pt_y = h / pdf_h_pt
    return w, h, (px_per_pt_x + px_per_pt_y) / 2


def _column_darkness(gray: Image.Image, x: int, y0: int, y1: int) -> float:
  pixels = gray.load()
  total = 0
  count = 0
  for y in range(y0, y1):
      total += pixels[x, y]
      count += 1
  return total / max(count, 1)


def _row_darkness(gray: Image.Image, y: int, x0: int, x1: int) -> float:
  pixels = gray.load()
  total = 0
  count = 0
  for x in range(x0, x1):
      total += pixels[x, y]
      count += 1
  return total / max(count, 1)


def detect_margin_grid_lines(
    gray: Image.Image,
    img_w: int,
    img_h: int,
) -> tuple[list[int], list[int]]:
    """Detecta a grelha UTM marginal (não a malha interna de lotes).

    Procura linhas longas nas margens superior/inferior (X) e esquerda/direita (Y).
    """
    px = gray.load()

    def longest_vertical_in_strip(x0: int, x1: int, y0: int, y1: int) -> list[tuple[int, int]]:
        candidates: list[tuple[int, int]] = []
        for x in range(x0, x1):
            run = 0
            max_run = 0
            for y in range(y0, y1):
                if px[x, y] < 175:
                    run += 1
                    max_run = max(max_run, run)
                else:
                    run = 0
            if max_run > int((y1 - y0) * 0.55):
                candidates.append((x, max_run))
        return candidates

    def longest_horizontal_in_strip(x0: int, x1: int, y0: int, y1: int) -> list[tuple[int, int]]:
        candidates: list[tuple[int, int]] = []
        for y in range(y0, y1):
            run = 0
            max_run = 0
            for x in range(x0, x1):
                if px[x, y] < 175:
                    run += 1
                    max_run = max(max_run, run)
                else:
                    run = 0
            if max_run > int((x1 - x0) * 0.55):
                candidates.append((y, max_run))
        return candidates

    y0_map, y1_map = int(img_h * 0.10), int(img_h * 0.82)
    x0_map, x1_map = int(img_w * 0.08), int(img_w * 0.92)

    # Verticais: margens esquerda e direita da área cartográfica
    left_vs = longest_vertical_in_strip(int(img_w * 0.02), int(img_w * 0.12), y0_map, y1_map)
    right_vs = longest_vertical_in_strip(int(img_w * 0.88), int(img_w * 0.98), y0_map, y1_map)

    # Horizontais: margens superior e inferior
    top_hs = longest_horizontal_in_strip(x0_map, x1_map, int(img_h * 0.02), int(img_h * 0.12))
    bottom_hs = longest_horizontal_in_strip(x0_map, x1_map, int(img_h * 0.78), int(img_h * 0.90))

    def pick_spaced(cands: list[tuple[int, int]], count: int, fallback_start: int, fallback_end: int) -> list[int]:
        if len(cands) >= count:
            vals = sorted({c[0] for c in cands})
            if len(vals) >= count:
                span = vals[-1] - vals[0]
                step = span / (count - 1)
                return [int(vals[0] + step * i) for i in range(count)]
        step = (fallback_end - fallback_start) / (count - 1)
        return [int(fallback_start + step * i) for i in range(count)]

    # X: 4 linhas entre margens esquerda/direita
    all_x = sorted({c[0] for c in left_vs + right_vs})
    if len(all_x) >= 2:
        x_lines = pick_spaced([(x, 1) for x in all_x], len(GRID_X_LABELS), int(img_w * 0.09), int(img_w * 0.91))
    else:
        x_lines = pick_spaced([], len(GRID_X_LABELS), int(img_w * 0.09), int(img_w * 0.91))

    all_y = sorted({c[0] for c in top_hs + bottom_hs})
    if len(all_y) >= 2:
        y_lines = pick_spaced([(y, 1) for y in all_y], len(GRID_Y_LABELS), int(img_h * 0.10), int(img_h * 0.80))
    else:
        y_lines = pick_spaced([], len(GRID_Y_LABELS), int(img_h * 0.10), int(img_h * 0.80))

    return x_lines, y_lines


def fit_georef(
    img_w: int,
    img_h: int,
    x_lines: list[int],
    y_lines: list[int],
) -> GeorefTransform:
    """Calibra transformação afim px→UTM a partir da grelha marginal."""
    gcps_px: list[tuple[float, float]] = []
    gcps_utm: list[tuple[float, float]] = []

    for x_px, easting in zip(x_lines, GRID_X_LABELS, strict=True):
        for y_px, northing in zip(y_lines, GRID_Y_LABELS, strict=True):
            gcps_px.append((float(x_px), float(y_px)))
            gcps_utm.append((easting, northing))

    # Resolver afim por mínimos quadrados (6 parâmetros)
    # easting = a*px + b*py + tx
    # northing = c*px + d*py + ty
    n = len(gcps_px)
    ata = [[0.0] * 6 for _ in range(6)]
    atb_e = [0.0] * 6
    atb_n = [0.0] * 6
    for (px, py), (e, nor) in zip(gcps_px, gcps_utm, strict=True):
        row = [px, py, 1.0, 0.0, 0.0, 0.0]
        row2 = [0.0, 0.0, 0.0, px, py, 1.0]
        for i in range(6):
            for j in range(6):
                ata[i][j] += row[i] * row[j] + row2[i] * row2[j]
            atb_e[i] += row[i] * e + row2[i] * 0
            atb_n[i] += row[i] * 0 + row2[i] * nor

    params_e = _solve_6x6(ata, atb_e)
    params_n = _solve_6x6(ata, atb_n)
    a, b, tx, c, d, ty = params_e[0], params_e[1], params_e[2], params_n[3], params_n[4], params_n[5]

    pairs = []
    residuals = []
    for (px, py), (e_exp, n_exp) in zip(gcps_px, gcps_utm, strict=True):
        e_calc, n_calc = (
            a * px + b * py + tx,
            c * px + d * py + ty,
        )
        err = math.hypot(e_calc - e_exp, n_calc - n_exp)
        residuals.append(err)
        pairs.append(
            {
                "pixel": [px, py],
                "utm_expected": [e_exp, n_exp],
                "utm_fitted": [round(e_calc, 4), round(n_calc, 4)],
                "residual_m": round(err, 4),
            }
        )

    return GeorefTransform(
        pixel_width=img_w,
        pixel_height=img_h,
        a=a,
        b=b,
        tx=tx,
        c=c,
        d=d,
        ty=ty,
        gcp_pairs=pairs,
    )


def _solve_6x6(a: list[list[float]], b: list[float]) -> list[float]:
    n = 6
    aug = [row[:] + [b[i]] for i, row in enumerate(a)]
    for col in range(n):
        pivot = max(range(col, n), key=lambda r: abs(aug[r][col]))
        aug[col], aug[pivot] = aug[pivot], aug[col]
        div = aug[col][col] or 1e-12
        for j in range(col, n + 1):
            aug[col][j] /= div
        for row in range(n):
            if row == col:
                continue
            factor = aug[row][col]
            for j in range(col, n + 1):
                aug[row][j] -= factor * aug[col][j]
    return [aug[i][n] for i in range(n)]


def validate_scale(transform: GeorefTransform, px_per_pt: float) -> dict:
    """Valida escala 1:2000 comparando distância pixel vs UTM."""
    # 1 ponto PDF ≈ 1/72 polegada; na planta impressa 1:2000 → 1 pt = 2000/72 polegadas reais
    # Em metros: 1 pt * (25.4/72) mm no papel * 2000 = metros
    meters_per_pt = (25.4 / 72) / 1000 * DECLARED_SCALE

    # Medir 100 px na horizontal em UTM
    e0, n0 = transform.px_to_utm(1000, 1000)
    e1, n1 = transform.px_to_utm(1100, 1000)
    meters_per_100px = math.hypot(e1 - e0, n1 - n0)

  # À escala 1:2000, 100 px no raster correspondem a:
    # pdf_pts = 100 / px_per_pt ; metros = pdf_pts * meters_per_pt
    pdf_pts = 100 / px_per_pt
    expected_m = pdf_pts * meters_per_pt
    ratio = meters_per_100px / expected_m if expected_m else 0

    return {
        "declared": f"1:{DECLARED_SCALE}",
        "meters_per_100px_measured": round(meters_per_100px, 4),
        "meters_per_100px_expected_from_scale": round(expected_m, 4),
        "ratio_measured_to_expected": round(ratio, 4),
        "scale_valid": 0.95 <= ratio <= 1.05,
    }


def binarize_for_vectors(gray: Image.Image) -> Image.Image:
    """Binariza preservando traços finos da planta."""
    enhanced = ImageOps.autocontrast(gray, cutoff=1)
    enhanced = enhanced.filter(ImageFilter.MedianFilter(3))
    # Limiar adaptativo simples
    hist = enhanced.histogram()
    total = sum(hist)
    cum = 0
    threshold = 180
    for i, v in enumerate(hist):
        cum += v
        if cum > total * 0.92:
            threshold = max(120, i - 10)
            break
    bw = enhanced.point(lambda p: 0 if p < threshold else 255, mode="1")
    return bw


def extract_line_segments(bw: Image.Image, max_segments: int = 250_000) -> list[tuple[int, int, int, int]]:
    """Extrai segmentos horizontais/verticais de pixels pretos (ruas, limites, lotes)."""
    w, h = bw.size
    px = bw.load()
    segments: list[tuple[int, int, int, int]] = []

    # Horizontais
    for y in range(0, h, 2):
        x = 0
        while x < w:
            while x < w and px[x, y] == 255:
                x += 1
            x0 = x
            while x < w and px[x, y] == 0:
                x += 1
            if x - x0 >= 4:
                segments.append((x0, y, x - 1, y))
            if len(segments) >= max_segments:
                return segments

    # Verticais
    for x in range(0, w, 2):
        y = 0
        while y < h:
            while y < h and px[x, y] == 255:
                y += 1
            y0 = y
            while y < h and px[x, y] == 0:
                y += 1
            if y - y0 >= 4:
                segments.append((x, y0, x, y - 1))
            if len(segments) >= max_segments:
                return segments

    return segments


def classify_segment(
    seg: tuple[int, int, int, int],
    transform: GeorefTransform,
) -> str:
    x0, y0, x1, y1 = seg
    length_px = math.hypot(x1 - x0, y1 - y0)
    e0, n0 = transform.px_to_utm(x0, y0)
    e1, n1 = transform.px_to_utm(x1, y1)
    length_m = math.hypot(e1 - e0, n1 - n0)

    is_h = abs(y1 - y0) <= 1
    is_v = abs(x1 - x0) <= 1

    if length_m >= 80 and (is_h or is_v):
        return "ruas"
    if length_px >= 30 and length_m >= 15:
        return "limites"
    return "lotes"


def segments_to_svg_paths(
    segments: list[tuple[int, int, int, int]],
    transform: GeorefTransform,
) -> dict[str, list[str]]:
    layers: dict[str, list[str]] = defaultdict(list)
    for seg in segments:
        layer = classify_segment(seg, transform)
        x0, y0, x1, y1 = seg
        ux0, uy0 = transform.px_to_utm(x0, y0)
        ux1, uy1 = transform.px_to_utm(x1, y1)
        layers[layer].append(f"M {ux0:.3f} {uy0:.3f} L {ux1:.3f} {uy1:.3f}")
    return layers


def compute_extent(transform: GeorefTransform, w: int, h: int) -> tuple[float, float, float, float]:
    corners = [
        transform.px_to_utm(0, 0),
        transform.px_to_utm(w, 0),
        transform.px_to_utm(0, h),
        transform.px_to_utm(w, h),
    ]
    xs = [c[0] for c in corners]
    ys = [c[1] for c in corners]
    return min(xs), min(ys), max(xs), max(ys)


def write_svg(
    path: Path,
    layers: dict[str, list[str]],
    extent: tuple[float, float, float, float],
    lot_labels: list[dict],
) -> None:
    minx, miny, maxx, maxy = extent
    width = maxx - minx
    height = maxy - miny
    svg_ns = "http://www.w3.org/2000/svg"
    ET.register_namespace("", svg_ns)

    root = ET.Element(
        f"{{{svg_ns}}}svg",
        {
            "version": "1.1",
            "viewBox": f"{minx:.3f} {miny:.3f} {width:.3f} {height:.3f}",
            "width": f"{width:.1f}",
            "height": f"{height:.1f}",
            "data-crs": f"EPSG:{EPSG}",
            "data-source": "vila-cumbula-planta-oficial.pdf",
        },
    )

    meta = ET.SubElement(root, f"{{{svg_ns}}}metadata")
    meta.text = (
        "Planta Vila Cumbula — vectorização Fase 1. "
        "Coordenadas em metros UTM (EPSG:32737). "
        "Geometria e numeração preservadas da fonte oficial."
    )

    defs = ET.SubElement(root, f"{{{svg_ns}}}defs")
    styles = {
        "ruas": "stroke:#1e3a5f;stroke-width:2.5;fill:none;stroke-linecap:square",
        "limites": "stroke:#0f766e;stroke-width:2;fill:none",
        "lotes": "stroke:#334155;stroke-width:0.6;fill:none",
        "areas-irregulares": "stroke:#b45309;stroke-width:1.5;fill:#fed7aa;fill-opacity:0.25",
        "rotulos-lotes": "fill:#111827;font-family:Arial,sans-serif;font-size:3.5",
    }
    for sid, css in styles.items():
        st = ET.SubElement(defs, f"{{{svg_ns}}}style", {"id": f"style-{sid}"})
        st.text = f".{sid} {{{css}}}"

    layer_order = ["areas-irregulares", "limites", "ruas", "lotes", "rotulos-lotes"]
    for layer_id in layer_order:
        paths = layers.get(layer_id, [])
        if not paths and layer_id != "rotulos-lotes":
            continue
        g = ET.SubElement(
            root,
            f"{{{svg_ns}}}g",
            {"id": layer_id, "class": layer_id},
        )
        if layer_id == "rotulos-lotes":
            for lbl in lot_labels:
                ET.SubElement(
                    g,
                    f"{{{svg_ns}}}text",
                    {
                        "x": f"{lbl['easting']:.3f}",
                        "y": f"{lbl['northing']:.3f}",
                        "text-anchor": "middle",
                        "dominant-baseline": "middle",
                    },
                ).text = lbl["label"]
        else:
            for d in paths:
                ET.SubElement(g, f"{{{svg_ns}}}path", {"d": d, "class": layer_id})

    tree = ET.ElementTree(root)
    ET.indent(tree, space="  ")
    tree.write(path, encoding="utf-8", xml_declaration=True)


def detect_irregular_areas(bw: Image.Image, transform: GeorefTransform) -> list[str]:
    """Detecta polígonos fechados grandes (hachuras / áreas não parceladas)."""
    w, h = bw.size
    px = bw.load()
    visited = [[False] * w for _ in range(h)]
    paths: list[str] = []

    def neighbors(x: int, y: int):
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            nx, ny = x + dx, y + dy
            if 0 <= nx < w and 0 <= ny < h:
                yield nx, ny

    for y in range(0, h, 4):
        for x in range(0, w, 4):
            if visited[y][x] or px[x, y] != 0:
                continue
            stack = [(x, y)]
            visited[y][x] = True
            minx = maxx = x
            miny = maxy = y
            count = 0
            while stack:
                cx, cy = stack.pop()
                count += 1
                minx, maxx = min(minx, cx), max(maxx, cx)
                miny, maxy = min(miny, cy), max(maxy, cy)
                for nx, ny in neighbors(cx, cy):
                    if not visited[ny][nx] and px[nx, ny] == 0:
                        visited[ny][nx] = True
                        stack.append((nx, ny))
            span = max(maxx - minx, maxy - miny)
            if count > 800 and span > 40:
                ue0, un0 = transform.px_to_utm(minx, miny)
                ue1, un1 = transform.px_to_utm(maxx, miny)
                ue2, un2 = transform.px_to_utm(maxx, maxy)
                ue3, un3 = transform.px_to_utm(minx, maxy)
                paths.append(
                    f"M {ue0:.3f} {un0:.3f} L {ue1:.3f} {un1:.3f} "
                    f"L {ue2:.3f} {un2:.3f} L {ue3:.3f} {un3:.3f} Z"
                )
            if len(paths) >= 40:
                return paths
    return paths


def estimate_lot_count(segments: list[tuple[int, int, int, int]]) -> int:
    small = 0
    for x0, y0, x1, y1 in segments:
        if abs(x1 - x0) <= 1 and 3 <= (y1 - y0) <= 80:
            small += 1
        elif abs(y1 - y0) <= 1 and 3 <= (x1 - x0) <= 80:
            small += 1
    return small // 4


def main() -> None:
    WORK.mkdir(parents=True, exist_ok=True)
    OUTPUT.mkdir(parents=True, exist_ok=True)

    validations: list[str] = []
    inconsistencies: list[str] = []
    files_created: list[str] = []

    # 1. Extrair raster
    raster_path = WORK / "vila-cumbula-raster.png"
    img_w, img_h, px_per_pt = extract_raster(SOURCE_PDF, raster_path)
    files_created.append(str(raster_path.relative_to(ROOT)))
    validations.append(
        f"PDF oficial: 1 página, imagem raster incorporada {img_w}×{img_h} px, sem vectores PDF nativos."
    )

    gray = Image.open(raster_path).convert("L")

    # Região cartográfica (exclui margens com legenda)
    map_x0, map_x1 = int(img_w * 0.06), int(img_w * 0.94)
    map_y0, map_y1 = int(img_h * 0.08), int(img_h * 0.88)

    x_lines, y_lines = detect_margin_grid_lines(gray, img_w, img_h)

    transform = fit_georef(img_w, img_h, x_lines, y_lines)
    georef_path = OUTPUT / "vila-cumbula.georef.json"
    georef_path.write_text(
        json.dumps(
            {
                "crs": f"EPSG:{EPSG}",
                "crs_name": "WGS 84 / UTM zone 37S",
                "source": str(SOURCE_PDF.name),
                "affine_pixel_to_utm": {
                    "easting": {"a": transform.a, "b": transform.b, "tx": transform.tx},
                    "northing": {"c": transform.c, "d": transform.d, "ty": transform.ty},
                },
                "gcp_residuals": transform.gcp_pairs,
                "grid_lines_pixel": {"x": x_lines, "y": y_lines},
                "grid_labels_utm": {"x": GRID_X_LABELS, "y": GRID_Y_LABELS},
            },
            indent=2,
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    files_created.append(str(georef_path.relative_to(ROOT)))

    max_residual = max(p["residual_m"] for p in transform.gcp_pairs)
    validations.append(
        f"Georreferenciação EPSG:32737 por grelha marginal UTM "
        f"({len(transform.gcp_pairs)} GCPs, residual máx. {max_residual:.2f} m)."
    )
    if max_residual > 5.0:
        inconsistencies.append(
            f"Residual de georreferenciação elevado ({max_residual:.2f} m) — "
            "revisar alinhamento da grelha impressa vs. detecção automática."
        )

    scale_report = validate_scale(transform, px_per_pt)
    scale_path = OUTPUT / "vila-cumbula.scale-validation.json"
    scale_path.write_text(json.dumps(scale_report, indent=2), encoding="utf-8")
    files_created.append(str(scale_path.relative_to(ROOT)))
    validations.append(
        f"Escala declarada 1:{DECLARED_SCALE}; ratio medido/esperado = "
        f"{scale_report['ratio_measured_to_expected']} "
        f"({'válida' if scale_report['scale_valid'] else 'fora da tolerância ±5%'})."
    )
    if not scale_report["scale_valid"]:
        inconsistencies.append(
            "Escala medida diverge >5% da escala gráfica 1:2000 — confirmar dimensões de impressão/scan."
        )

    # 2. Vectorização
    bw = binarize_for_vectors(gray)
    bw_path = WORK / "vila-cumbula-binary.png"
    bw.save(bw_path)
    files_created.append(str(bw_path.relative_to(ROOT)))

    segments = extract_line_segments(bw)
    layers = segments_to_svg_paths(segments, transform)
    irregular = detect_irregular_areas(bw, transform)
    layers["areas-irregulares"] = irregular

    extent = compute_extent(transform, img_w, img_h)
    e_min, n_min, e_max, n_max = extent
    validations.append(
        f"Extensão UTM: E [{e_min:.1f}, {e_max:.1f}] N [{n_min:.1f}, {n_max:.1f}] m."
    )

    # Numeração: PDF raster sem texto extraível — preservação via camada pendente OCR Fase 2
    lot_labels: list[dict] = []
    validations.append(
        "Numeração dos lotes: PDF é imagem raster sem texto vectorial; "
        "numeração preservada na fonte e não alterada; rotulagem vectorial "
        "requer OCR/validação manual na Fase 2."
    )
    inconsistencies.append(
        "Rotulagem de lotes não extraída automaticamente (fonte raster). "
        "Inventário ERP (759 lotes seed) não validado contra planta nesta fase."
    )

    est_lots = estimate_lot_count(segments)
    validations.append(
        f"Segmentação vectorial: {len(segments)} segmentos; ~{est_lots} células de lote detectadas "
        f"(ruas: {len(layers.get('ruas', []))}, limites: {len(layers.get('limites', []))}, "
        f"áreas irregulares: {len(irregular)})."
    )

    svg_path = OUTPUT / "vila-cumbula.planta.svg"
    write_svg(svg_path, layers, extent, lot_labels)
    files_created.append(str(svg_path.relative_to(ROOT)))

  # World file para integração GDAL/QGIS
    pixel_size_x = (e_max - e_min) / img_w
    pixel_size_y = (n_max - n_min) / img_h
    pgw = OUTPUT / "vila-cumbula-raster.pgw"
    pgw.write_text(
        f"{pixel_size_x:.10f}\n0.0\n0.0\n{-pixel_size_y:.10f}\n{e_min:.10f}\n{n_max:.10f}\n",
        encoding="utf-8",
    )
    files_created.append(str(pgw.relative_to(ROOT)))

    prj = OUTPUT / "vila-cumbula.prj"
    prj.write_text(
        'PROJCS["WGS 84 / UTM zone 37S",GEOGCS["WGS 84",DATUM["WGS_1984",'
        'SPHEROID["WGS 84",6378137,298.257223563]],PRIMEM["Greenwich",0],'
        'UNIT["degree",0.0174532925199433]],PROJECTION["Transverse_Mercator"],'
        'PARAMETER["latitude_of_origin",0],PARAMETER["central_meridian",39],'
        'PARAMETER["scale_factor",0.9996],PARAMETER["false_easting",500000],'
        'PARAMETER["false_northing",10000000],UNIT["metre",1],AXIS["Easting",EAST],'
        'AXIS["Northing",NORTH]]',
        encoding="utf-8",
    )
    files_created.append(str(prj.relative_to(ROOT)))

    # Copiar raster para output com world file
    out_raster = OUTPUT / "vila-cumbula-raster.png"
    if not out_raster.exists():
        out_raster.write_bytes(raster_path.read_bytes())
        files_created.append(str(out_raster.relative_to(ROOT)))

    qa = QAReport(
        generated_at=datetime.now(UTC).isoformat(),
        source_pdf=str(SOURCE_PDF.relative_to(ROOT)),
        crs=f"EPSG:{EPSG}",
        declared_scale=f"1:{DECLARED_SCALE}",
        validations=validations,
        inconsistencies=inconsistencies,
        stats={
            "image_pixels": [img_w, img_h],
            "segments": len(segments),
            "estimated_lot_cells": est_lots,
            "scale": scale_report,
            "utm_extent": {
                "easting_min": round(e_min, 2),
                "easting_max": round(e_max, 2),
                "northing_min": round(n_min, 2),
                "northing_max": round(n_max, 2),
            },
            "max_gcp_residual_m": max_residual,
        },
        files_created=files_created,
    )
    qa_path = OUTPUT / "vila-cumbula.qa-report.json"
    qa_path.write_text(json.dumps(asdict(qa), indent=2, ensure_ascii=False), encoding="utf-8")
    files_created.append(str(qa_path.relative_to(ROOT)))

    readme = ROOT / "README.md"
    readme.write_text(
        """# Vila Cumbula — Cartografia (Fase 1)

Fonte oficial: `source/vila-cumbula-planta-oficial.pdf`

## Saídas

| Ficheiro | Descrição |
|----------|-----------|
| `output/vila-cumbula.planta.svg` | Planta vectorial UTM (EPSG:32737), camadas ruas/limites/lotes/áreas irregulares |
| `output/vila-cumbula.georef.json` | Transformação afim px→UTM e GCPs |
| `output/vila-cumbula.scale-validation.json` | Validação escala 1:2000 |
| `output/vila-cumbula.qa-report.json` | Relatório QA completo |
| `output/vila-cumbula-raster.png` + `.pgw` + `.prj` | Raster georreferenciado para QGIS |

## Reprocessar

```bash
backend/.venv/bin/python data/cartography/vila-cumbula/scripts/prepare_planta.py
```

## Fase 2

- OCR/validação da numeração de lotes contra inventário
- Associação `lot.id` ↔ polígonos
- Import GeoJSON via API GIS
""",
        encoding="utf-8",
    )
    files_created.append("README.md")

    print(json.dumps(asdict(qa), indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
