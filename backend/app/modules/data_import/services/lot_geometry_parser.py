"""Parse optional geometry fields from lot import rows."""

from __future__ import annotations

import json
from decimal import Decimal
from typing import Any

from app.modules.gis.services.geometry import normalize_polygon, parse_geojson_geometry, parse_stored_coordinates


def _parse_decimal(value: Any) -> Decimal | None:
    if value is None or str(value).strip() == '':
        return None
    try:
        parsed = Decimal(str(value).strip().replace(',', '.'))
    except Exception:
        return None
    return parsed if parsed > 0 else None


def parse_import_geometry(
    mapped: dict[str, Any],
    *,
    development_crs: str | None = None,
) -> tuple[dict[str, Any] | None, str | None]:
    """Return (coordinates_payload, error_message)."""
    geometry_raw = mapped.get('geometry_json')
    easting = _parse_decimal(mapped.get('centroid_easting'))
    northing = _parse_decimal(mapped.get('centroid_northing'))

    if geometry_raw:
        try:
            payload = json.loads(geometry_raw) if isinstance(geometry_raw, str) else geometry_raw
        except json.JSONDecodeError:
            return None, 'Geometria JSON inválida'

        if isinstance(payload, dict):
            if payload.get('type') == 'Feature' and isinstance(payload.get('geometry'), dict):
                payload = payload['geometry']
            if 'geometry' in payload and isinstance(payload['geometry'], dict):
                normalized = parse_geojson_geometry(payload['geometry'])
                if not normalized:
                    return None, 'Geometria inválida'
                coords = dict(payload)
                coords['geometry'] = normalized['geometry']
                coords.setdefault('centroid', normalized['centroid'])
                coords.setdefault('bounds', normalized['bounds'])
                if development_crs and 'crs' not in coords:
                    coords['crs'] = development_crs
                return coords, None
            if payload.get('type') in {'Polygon', 'MultiPolygon'}:
                normalized = parse_geojson_geometry(payload)
                if not normalized:
                    return None, 'Geometria inválida'
                coords = {
                    'geometry': normalized['geometry'],
                    'centroid': normalized['centroid'],
                    'bounds': normalized['bounds'],
                }
                if development_crs:
                    coords['crs'] = development_crs
                return coords, None
        return None, 'Geometria inválida'

    if easting is not None and northing is not None:
        ring = [
            [float(easting) - 1, float(northing) - 1],
            [float(easting) + 1, float(northing) - 1],
            [float(easting) + 1, float(northing) + 1],
            [float(easting) - 1, float(northing) + 1],
            [float(easting) - 1, float(northing) - 1],
        ]
        normalized = normalize_polygon(ring)
        coords = {
            'geometry': normalized['geometry'],
            'centroid': [float(easting), float(northing)],
            'bounds': normalized['bounds'],
        }
        if development_crs:
            coords['crs'] = development_crs
        return coords, None

    return None, None


def centroid_key_from_coordinates(coordinates: dict[str, Any] | None) -> str | None:
    if not coordinates:
        return None
    parsed = parse_stored_coordinates(coordinates)
    if not parsed:
        return None
    centroid = parsed.get('centroid')
    if not isinstance(centroid, list) or len(centroid) < 2:
        return None
    return f'{round(float(centroid[0]), 3)}:{round(float(centroid[1]), 3)}'


def centroid_key_from_row(mapped: dict[str, Any], coordinates: dict[str, Any] | None) -> str | None:
    easting = _parse_decimal(mapped.get('centroid_easting'))
    northing = _parse_decimal(mapped.get('centroid_northing'))
    if easting is not None and northing is not None:
        return f'{round(float(easting), 3)}:{round(float(northing), 3)}'
    return centroid_key_from_coordinates(coordinates)
