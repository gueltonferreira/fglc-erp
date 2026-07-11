"""Normalização e parsing de geometrias GIS (GeoJSON, SVG, DXF futuro)."""

from __future__ import annotations

from typing import Any


def _ring_centroid(ring: list[list[float]]) -> list[float]:
    if not ring:
        return [0.0, 0.0]

    points = ring[:-1] if len(ring) > 1 and ring[0] == ring[-1] else list(ring)
    if len(points) < 3:
        xs = [p[0] for p in points]
        ys = [p[1] for p in points]
        if not xs:
            return [0.0, 0.0]
        return [sum(xs) / len(xs), sum(ys) / len(ys)]

    area = 0.0
    cx = 0.0
    cy = 0.0
    for i, point in enumerate(points):
        nxt = points[(i + 1) % len(points)]
        cross = point[0] * nxt[1] - nxt[0] * point[1]
        area += cross
        cx += (point[0] + nxt[0]) * cross
        cy += (point[1] + nxt[1]) * cross

    area *= 0.5
    if area == 0:
        xs = [p[0] for p in points]
        ys = [p[1] for p in points]
        return [sum(xs) / len(xs), sum(ys) / len(ys)]

    cx /= 6.0 * area
    cy /= 6.0 * area
    return [cx, cy]


def _bounds_from_ring(ring: list[list[float]]) -> dict[str, float]:
    xs = [p[0] for p in ring]
    ys = [p[1] for p in ring]
    return {
        'minX': min(xs),
        'minY': min(ys),
        'maxX': max(xs),
        'maxY': max(ys),
    }


def normalize_polygon(ring: list[list[float]]) -> dict[str, Any]:
    """Normaliza anel de coordenadas para estrutura GIS interna."""
    centroid = _ring_centroid(ring)
    bounds = _bounds_from_ring(ring)
    return {
        'format': 'geojson',
        'geometry': {'type': 'Polygon', 'coordinates': [ring]},
        'centroid': centroid,
        'bounds': bounds,
    }


def parse_geojson_geometry(geometry: dict[str, Any]) -> dict[str, Any] | None:
    """Extrai polígono e metadados de geometria GeoJSON."""
    gtype = geometry.get('type')
    coords = geometry.get('coordinates')
    if gtype == 'Polygon' and coords:
        ring = [[float(p[0]), float(p[1])] for p in coords[0]]
        return normalize_polygon(ring)
    if gtype == 'MultiPolygon' and coords:
        ring = [[float(p[0]), float(p[1])] for p in coords[0][0]]
        return normalize_polygon(ring)
    return None


def parse_stored_coordinates(data: dict[str, Any] | None) -> dict[str, Any] | None:
    """Lê coordenadas armazenadas em `lots.coordinates`."""
    if not data:
        return None
    if 'geometry' in data and isinstance(data['geometry'], dict):
        parsed = parse_geojson_geometry(data['geometry'])
        if parsed:
            if data.get('centroid'):
                parsed['centroid'] = data['centroid']
            return parsed
    if data.get('type') == 'Polygon' and data.get('coordinates'):
        return parse_geojson_geometry(data)
    if 'polygon' in data and isinstance(data['polygon'], list):
        ring = [[float(p[0]), float(p[1])] for p in data['polygon']]
        return normalize_polygon(ring)
    return None


def parse_geojson_feature_collection(
    payload: dict[str, Any],
) -> list[dict[str, Any]]:
    """Prepara importação GeoJSON — devolve features com geometria normalizada."""
    features = payload.get('features', [])
    result: list[dict[str, Any]] = []
    for feature in features:
        geometry = feature.get('geometry')
        if not geometry:
            continue
        normalized = parse_geojson_geometry(geometry)
        if not normalized:
            continue
        props = feature.get('properties') or {}
        result.append(
            {
                'code': props.get('code') or props.get('Código') or props.get('codigo'),
                'lot_id': props.get('lot_id') or props.get('lotId') or props.get('id'),
                'lot_number': props.get('lot_number') or props.get('numero') or props.get('Lote'),
                'block': props.get('block') or props.get('quadra') or props.get('Quadra'),
                'geometry': normalized,
                'properties': props,
            }
        )
    return result


def parse_svg_path_d(_path_d: str) -> dict[str, Any] | None:
    """Stub para importação SVG — arquitectura preparada (Release futura)."""
    return None


def parse_dxf_entities(_content: str) -> list[dict[str, Any]]:
    """Stub para importação DXF — arquitectura preparada (Release futura)."""
    return []


def utm_to_wgs84(
    easting: float,
    northing: float,
    *,
    zone: int = 37,
    southern: bool = True,
) -> tuple[float, float]:
    """Converte UTM (WGS84) para latitude/longitude — apenas visualização GIS."""
    import math

    a = 6378137.0
    ecc_squared = 0.00669438
    k0 = 0.9996

    x = easting - 500000.0
    y = northing
    if southern:
        y -= 10000000.0

    ecc_prime_squared = ecc_squared / (1 - ecc_squared)
    m = y / k0
    mu = m / (a * (1 - ecc_squared / 4 - 3 * ecc_squared ** 2 / 64 - 5 * ecc_squared ** 3 / 256))

    e1 = (1 - math.sqrt(1 - ecc_squared)) / (1 + math.sqrt(1 - ecc_squared))
    phi1_rad = (
        mu
        + (3 * e1 / 2 - 27 * e1 ** 3 / 32) * math.sin(2 * mu)
        + (21 * e1 ** 2 / 16 - 55 * e1 ** 4 / 32) * math.sin(4 * mu)
        + (151 * e1 ** 3 / 96) * math.sin(6 * mu)
    )

    n1 = a / math.sqrt(1 - ecc_squared * math.sin(phi1_rad) ** 2)
    t1 = math.tan(phi1_rad) ** 2
    c1 = ecc_prime_squared * math.cos(phi1_rad) ** 2
    r1 = a * (1 - ecc_squared) / (1 - ecc_squared * math.sin(phi1_rad) ** 2) ** 1.5
    d = x / (n1 * k0)

    lat_rad = phi1_rad - (n1 * math.tan(phi1_rad) / r1) * (
        d ** 2 / 2
        - (5 + 3 * t1 + 10 * c1 - 4 * c1 ** 2 - 9 * ecc_prime_squared)
        * d ** 4
        / 24
        + (61 + 90 * t1 + 298 * c1 + 45 * t1 ** 2 - 252 * ecc_prime_squared - 3 * c1 ** 2)
        * d ** 6
        / 720
    )
    lon_rad = (
        d
        - (1 + 2 * t1 + c1) * d ** 3 / 6
        + (5 - 2 * c1 + 28 * t1 - 3 * c1 ** 2 + 8 * ecc_prime_squared + 24 * t1 ** 2)
        * d ** 5
        / 120
    ) / math.cos(phi1_rad)
    lon_rad += math.radians((zone - 1) * 6 - 180 + 3)

    return round(math.degrees(lat_rad), 6), round(math.degrees(lon_rad), 6)
