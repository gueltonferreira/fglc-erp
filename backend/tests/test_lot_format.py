"""Testes do helper central de dimensões de lotes."""

from decimal import Decimal

import pytest

from app.core.lot_format import (
    calculate_lot_area_from_dimensions,
    extract_dimensions_from_coordinates,
    format_lot_area,
    format_lot_dimension_line,
    format_lot_dimensions_display,
    has_lot_dimensions,
    resolve_lot_width_length,
)


def test_format_30x40():
    assert format_lot_dimension_line(width=Decimal('30'), length=Decimal('40')) == '30 × 40 m'
    assert (
        format_lot_dimensions_display(area=Decimal('1200'), width=Decimal('30'), length=Decimal('40'))
        == '30 × 40 m (1 200 m²)'
    )


def test_format_20x46():
    assert format_lot_dimension_line(width=Decimal('20'), length=Decimal('46')) == '20 × 46 m'
    assert format_lot_area(Decimal('920')) == '920 m²'


def test_irregular_lot_area_only():
    assert format_lot_dimension_line() is None
    assert format_lot_dimensions_display(area=Decimal('850')) == '850 m²'
    assert not has_lot_dimensions()


def test_calculate_area_from_dimensions():
    assert calculate_lot_area_from_dimensions(30, 40) == Decimal('1200.00')
    assert calculate_lot_area_from_dimensions(20, 46) == Decimal('920.00')


def test_extract_from_coordinates_metadata():
    coords = {'width': 30, 'length': 40}
    assert resolve_lot_width_length(coordinates=coords) == (Decimal('30'), Decimal('40'))


def test_extract_from_rectangular_polygon():
    coords = {
        'geometry': {
            'type': 'Polygon',
            'coordinates': [[[0, 0], [30, 0], [30, 40], [0, 40], [0, 0]]],
        }
    }
    width, length = extract_dimensions_from_coordinates(coords)
    assert width == Decimal('30.00')
    assert length == Decimal('40.00')


def test_irregular_polygon_has_no_dimensions():
    coords = {
        'geometry': {
            'type': 'Polygon',
            'coordinates': [
                [
                    [0, 0],
                    [10, 0],
                    [15, 5],
                    [12, 15],
                    [0, 10],
                    [0, 0],
                ]
            ],
        }
    }
    assert extract_dimensions_from_coordinates(coords) == (None, None)


@pytest.mark.parametrize(
    'width,length',
    [
        (Decimal('30'), Decimal('40')),
        (Decimal('15'), Decimal('30')),
        (Decimal('20'), Decimal('46')),
    ],
)
def test_regression_never_area_only_when_dimensions_exist(width, length):
    area = calculate_lot_area_from_dimensions(width, length)
    display = format_lot_dimensions_display(area=area, width=width, length=length, include_area=False)
    assert '×' in display
    assert display.endswith(' m')
    assert not display.endswith('m²')
