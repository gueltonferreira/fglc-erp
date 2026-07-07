import pytest

from app.modules.gis.services.geometry import (
    normalize_polygon,
    parse_geojson_geometry,
    parse_stored_coordinates,
)


def test_normalize_polygon_computes_centroid():
    ring = [[0, 0], [100, 0], [100, 50], [0, 50], [0, 0]]
    result = normalize_polygon(ring)
    assert result['centroid'] == [50.0, 25.0]
    assert result['bounds']['max_x'] == 100


def test_parse_geojson_polygon():
    geometry = {
        'type': 'Polygon',
        'coordinates': [[[10, 20], [30, 20], [30, 40], [10, 40], [10, 20]]],
    }
    parsed = parse_geojson_geometry(geometry)
    assert parsed is not None
    assert parsed['geometry']['type'] == 'Polygon'


def test_parse_stored_coordinates_legacy_polygon_key():
    data = {'polygon': [[0, 0], [10, 0], [10, 10], [0, 10]]}
    parsed = parse_stored_coordinates(data)
    assert parsed is not None
    assert parsed['centroid'][0] == 5.0
