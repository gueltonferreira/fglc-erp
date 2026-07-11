"""Formatação centralizada de dimensões e área de lotes (padrão Moçambique)."""

from __future__ import annotations

import math
from decimal import Decimal, ROUND_HALF_UP
from typing import Any


def _quantize(value: Decimal) -> Decimal:
    return value.quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)


def _to_decimal(value: Any) -> Decimal | None:
    if value is None:
        return None
    try:
        parsed = Decimal(str(value))
    except Exception:
        return None
    if parsed <= 0:
        return None
    return parsed


def _format_number(value: Decimal | float | int) -> str:
    numeric = float(value)
    if numeric == int(numeric):
        return f'{int(numeric):,}'.replace(',', ' ')
    formatted = f'{numeric:,.2f}'.replace(',', ' ')
    if '.' in formatted:
        formatted = formatted.rstrip('0').rstrip('.')
    return formatted


def format_dimension_value(value: Decimal | float | int) -> str:
    return _format_number(_quantize(_to_decimal(value) or Decimal('0')))


def extract_dimensions_from_coordinates(coordinates: dict | None) -> tuple[Decimal | None, Decimal | None]:
    """Extrai largura/comprimento de metadados ou polígono rectangular axis-aligned."""
    if not coordinates or not isinstance(coordinates, dict):
        return None, None

    width = _to_decimal(coordinates.get('width'))
    length = _to_decimal(coordinates.get('length'))
    if width and length:
        return width, length

    geometry = coordinates.get('geometry')
    if not isinstance(geometry, dict) or geometry.get('type') != 'Polygon':
        return None, None

    coords = geometry.get('coordinates')
    if not coords or not isinstance(coords, list) or not coords:
        return None, None

    ring = coords[0]
    if not isinstance(ring, list) or len(ring) < 4:
        return None, None

    points = [p for p in ring if isinstance(p, list) and len(p) >= 2]
    if len(points) < 4:
        return None, None

    unique_points: list[tuple[float, float]] = []
    for point in points:
        key = (round(point[0], 4), round(point[1], 4))
        if not unique_points or unique_points[-1] != key:
            unique_points.append(key)
    if len(unique_points) > 1 and unique_points[0] == unique_points[-1]:
        unique_points = unique_points[:-1]

    if len(unique_points) != 4:
        return None, None

    def edge(a: tuple[float, float], b: tuple[float, float]) -> float:
        return math.hypot(b[0] - a[0], b[1] - a[1])

    edges = [edge(unique_points[i], unique_points[(i + 1) % 4]) for i in range(4)]
    if any(length <= 0 for length in edges):
        return None, None

    first = edges[0]
    second = edges[1]
    return _quantize(Decimal(str(first))), _quantize(Decimal(str(second)))


def resolve_lot_width_length(
    *,
    width: Decimal | None = None,
    length: Decimal | None = None,
    coordinates: dict | None = None,
) -> tuple[Decimal | None, Decimal | None]:
    resolved_width = _to_decimal(width)
    resolved_length = _to_decimal(length)
    if resolved_width and resolved_length:
        return resolved_width, resolved_length
    return extract_dimensions_from_coordinates(coordinates)


def calculate_lot_area_from_dimensions(width: Decimal | float | int, length: Decimal | float | int) -> Decimal:
    w = _to_decimal(width)
    l = _to_decimal(length)
    if not w or not l:
        raise ValueError('Largura e comprimento são obrigatórios para calcular a área')
    return _quantize(w * l)


def format_lot_area(area: Decimal | float | int | str) -> str:
    parsed = _to_decimal(area)
    if not parsed:
        return '—'
    return f'{_format_number(parsed)} m²'


def format_lot_dimension_line(
    *,
    width: Decimal | None = None,
    length: Decimal | None = None,
    coordinates: dict | None = None,
) -> str | None:
    w, l = resolve_lot_width_length(width=width, length=length, coordinates=coordinates)
    if not w or not l:
        return None
    return f'{format_dimension_value(w)} × {format_dimension_value(l)} m'


def format_lot_dimensions_display(
    *,
    area: Decimal | float | int | str,
    width: Decimal | None = None,
    length: Decimal | None = None,
    coordinates: dict | None = None,
    include_area: bool = True,
) -> str:
    """Dimensão principal; área complementar entre parênteses quando existir largura/comprimento."""
    dimension_line = format_lot_dimension_line(width=width, length=length, coordinates=coordinates)
    area_text = format_lot_area(area)
    if dimension_line:
        if include_area:
            return f'{dimension_line} ({area_text})'
        return dimension_line
    return area_text


def has_lot_dimensions(
    *,
    width: Decimal | None = None,
    length: Decimal | None = None,
    coordinates: dict | None = None,
) -> bool:
    w, l = resolve_lot_width_length(width=width, length=length, coordinates=coordinates)
    return bool(w and l)


def apply_lot_dimension_defaults(payload: dict[str, Any]) -> dict[str, Any]:
    """Calcula área a partir de largura/comprimento quando ambos estão presentes."""
    width = _to_decimal(payload.get('width'))
    length = _to_decimal(payload.get('length'))
    if width and length:
        payload['width'] = width
        payload['length'] = length
        payload['area'] = calculate_lot_area_from_dimensions(width, length)
    return payload
