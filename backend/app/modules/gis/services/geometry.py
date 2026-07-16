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


def _looks_like_wgs84(x: float, y: float) -> bool:
    return abs(x) <= 180 and abs(y) <= 90


def _looks_like_utm(x: float, y: float) -> bool:
    return x >= 100_000 and y >= 1_000_000


def detect_coordinate_system(ring: list[list[float]]) -> str:
    """Classifica anel: wgs84 (lng/lat), utm ou planar local."""
    if not ring:
        return 'planar'
    wgs84_hits = sum(1 for p in ring if _looks_like_wgs84(p[0], p[1]))
    utm_hits = sum(1 for p in ring if _looks_like_utm(p[0], p[1]))
    if wgs84_hits == len(ring):
        return 'wgs84'
    if utm_hits >= max(1, len(ring) // 2):
        return 'utm'
    return 'planar'


def parse_utm_zone(gis_config: dict[str, Any] | None) -> tuple[int, bool]:
    zone = 37
    southern = True
    if not gis_config:
        return zone, southern
    if 'zone' in gis_config:
        zone = int(gis_config['zone'])
    crs = gis_config.get('crs')
    if isinstance(crs, str):
        if crs.startswith('EPSG:327'):
            try:
                zone = int(crs.replace('EPSG:327', ''))
                southern = True
            except ValueError:
                pass
        elif crs.startswith('EPSG:326'):
            try:
                zone = int(crs.replace('EPSG:326', ''))
                southern = False
            except ValueError:
                pass
    southern = bool(gis_config.get('southern', southern))
    return zone, southern


def _origin_utm(gis_config: dict[str, Any] | None) -> tuple[float, float] | None:
    if not gis_config:
        return None
    origin = gis_config.get('origin_utm')
    if isinstance(origin, (list, tuple)) and len(origin) >= 2:
        return float(origin[0]), float(origin[1])
    affine = gis_config.get('affine_pixel_to_utm')
    if isinstance(affine, dict):
        easting = affine.get('easting') or {}
        northing = affine.get('northing') or {}
        if 'tx' in easting and 'ty' in northing:
            return float(easting['tx']), float(northing['ty'])
    anchor = gis_config.get('anchor')
    if isinstance(anchor, dict):
        lat = anchor.get('lat') or anchor.get('latitude')
        lng = anchor.get('lng') or anchor.get('lon') or anchor.get('longitude')
        if lat is not None and lng is not None:
            return utm_from_wgs84(float(lat), float(lng), gis_config=gis_config)
    return None


def utm_from_wgs84(
    latitude: float,
    longitude: float,
    *,
    gis_config: dict[str, Any] | None = None,
    zone: int | None = None,
    southern: bool | None = None,
) -> tuple[float, float]:
    """Converte lat/lng para UTM — usado para ancorar coordenadas planares locais."""
    import math

    parsed_zone, parsed_southern = parse_utm_zone(gis_config)
    zone = zone if zone is not None else parsed_zone
    southern = parsed_southern if southern is None else southern

    a = 6378137.0
    ecc_squared = 0.00669438
    k0 = 0.9996

    lat_rad = math.radians(latitude)
    lon_rad = math.radians(longitude)
    lon_origin = math.radians((zone - 1) * 6 - 180 + 3)

    ecc_prime_squared = ecc_squared / (1 - ecc_squared)
    n = a / math.sqrt(1 - ecc_squared * math.sin(lat_rad) ** 2)
    t = math.tan(lat_rad) ** 2
    c = ecc_prime_squared * math.cos(lat_rad) ** 2
    aa = math.cos(lat_rad) * (lon_rad - lon_origin)

    m = a * (
        (1 - ecc_squared / 4 - 3 * ecc_squared ** 2 / 64 - 5 * ecc_squared ** 3 / 256)
        * lat_rad
        - (3 * ecc_squared / 8 + 3 * ecc_squared ** 2 / 32 + 45 * ecc_squared ** 3 / 1024)
        * math.sin(2 * lat_rad)
        + (15 * ecc_squared ** 2 / 256 + 45 * ecc_squared ** 3 / 1024) * math.sin(4 * lat_rad)
        - (35 * ecc_squared ** 3 / 3072) * math.sin(6 * lat_rad)
    )

    easting = k0 * n * (
        aa
        + (1 - t + c) * aa ** 3 / 6
        + (5 - 18 * t + t ** 2 + 72 * c - 58 * ecc_prime_squared) * aa ** 5 / 120
    ) + 500000.0

    northing = k0 * (
        m
        + n
        * math.tan(lat_rad)
        * (
            aa ** 2 / 2
            + (5 - t + 9 * c + 4 * c ** 2) * aa ** 4 / 24
            + (61 - 58 * t + t ** 2 + 600 * c - 330 * ecc_prime_squared) * aa ** 6 / 720
        )
    )
    if southern:
        northing += 10_000_000.0
    return round(easting, 3), round(northing, 3)


def _planar_to_utm(x: float, y: float, origin: tuple[float, float]) -> tuple[float, float]:
    """Converte coordenadas planares locais (metros) para UTM via origem do empreendimento."""
    flip_y = True
    northing = origin[1] - y if flip_y else origin[1] + y
    return origin[0] + x, northing


def _point_to_wgs84(
    x: float,
    y: float,
    *,
    system: str,
    zone: int,
    southern: bool,
    origin_utm: tuple[float, float] | None,
) -> tuple[float, float]:
    if system == 'wgs84':
        return y, x
    easting, northing = (x, y)
    if system == 'planar':
        if origin_utm is None:
            raise ValueError('Coordenadas planares sem origem UTM no gis_config do empreendimento')
        easting, northing = _planar_to_utm(x, y, origin_utm)
    lat, lng = utm_to_wgs84(easting, northing, zone=zone, southern=southern)
    return lat, lng


def ring_to_wgs84(
    ring: list[list[float]],
    gis_config: dict[str, Any] | None = None,
) -> list[list[float]]:
    """Converte anel para GeoJSON WGS84 [lng, lat]."""
    system = detect_coordinate_system(ring)
    zone, southern = parse_utm_zone(gis_config)
    origin = _origin_utm(gis_config)
    converted: list[list[float]] = []
    for point in ring:
        lat, lng = _point_to_wgs84(
            float(point[0]),
            float(point[1]),
            system=system,
            zone=zone,
            southern=southern,
            origin_utm=origin,
        )
        converted.append([lng, lat])
    return converted


def bounds_from_wgs84_ring(ring: list[list[float]]) -> dict[str, float]:
    lats = [p[1] for p in ring]
    lngs = [p[0] for p in ring]
    return {
        'south': min(lats),
        'north': max(lats),
        'west': min(lngs),
        'east': max(lngs),
    }


def enrich_coordinates_with_wgs84(
    data: dict[str, Any],
    gis_config: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Anexa geometria WGS84 normalizada a `lots.coordinates`."""
    parsed = parse_stored_coordinates(data)
    if not parsed:
        return data

    ring = parsed['geometry']['coordinates'][0]
    wgs84_ring = ring_to_wgs84(ring, gis_config)
    wgs84_centroid = _ring_centroid(wgs84_ring)
    enriched = dict(data)
    enriched['wgs84'] = {
        'geometry': {'type': 'Polygon', 'coordinates': [wgs84_ring]},
        'centroid': wgs84_centroid,
        'bounds': bounds_from_wgs84_ring(wgs84_ring),
    }
    if gis_config and gis_config.get('crs') and 'crs' not in enriched:
        enriched['crs'] = gis_config['crs']
    return enriched


def wgs84_geometry_from_stored(
    data: dict[str, Any] | None,
    gis_config: dict[str, Any] | None = None,
) -> dict[str, Any] | None:
    """Obtém polígono WGS84 a partir de coordenadas armazenadas (com cache)."""
    if not data:
        return None
    cached = data.get('wgs84')
    if isinstance(cached, dict) and cached.get('geometry'):
        return cached
    parsed = parse_stored_coordinates(data)
    if not parsed:
        return None
    ring = parsed['geometry']['coordinates'][0]
    wgs84_ring = ring_to_wgs84(ring, gis_config)
    return {
        'geometry': {'type': 'Polygon', 'coordinates': [wgs84_ring]},
        'centroid': _ring_centroid(wgs84_ring),
        'bounds': bounds_from_wgs84_ring(wgs84_ring),
    }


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
