"""Normalização e parsing de geometrias GIS (GeoJSON, SVG, DXF futuro)."""

from __future__ import annotations

from typing import Any


def _ring_centroid(ring: list[list[float]]) -> list[float]:
    if not ring:
        return [0.0, 0.0]
    xs = [p[0] for p in ring]
    ys = [p[1] for p in ring]
    return [sum(xs) / len(xs), sum(ys) / len(ys)]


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
