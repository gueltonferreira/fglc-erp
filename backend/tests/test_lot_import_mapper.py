from decimal import Decimal

from io import BytesIO

import pytest
from openpyxl import Workbook

from app.modules.data_import.services.column_mapper import auto_map_columns, map_row
from app.modules.data_import.services.excel_io import build_template_xlsx, parse_xlsx


def test_auto_map_columns_portuguese_headers():
    headers = ['Código', 'Quadra', 'Número', 'Tipo', 'Área', 'Preço Base', 'Estado', 'Observações']
    mapping = auto_map_columns(headers)
    assert mapping['code'] == 'Código'
    assert mapping['block'] == 'Quadra'
    assert mapping['lot_number'] == 'Número'
    assert mapping['price'] == 'Preço Base'


def test_map_row_parses_decimal_with_comma():
    raw = {
        '_row_number': 2,
        'Área': '250,5',
        'Preço Base': '500000',
        'Estado': 'Disponível',
    }
    mapping = {'area': 'Área', 'price': 'Preço Base', 'status': 'Estado'}
    mapped = map_row(raw, mapping)
    assert mapped['area'] is not None
    assert mapped['status'] == 'available'


def test_map_row_parses_price_with_thousands():
    raw = {'_row_number': 2, 'Preço Base': '1.500.000,00'}
    mapped = map_row(raw, {'price': 'Preço Base'})
    assert mapped['price'] == Decimal('1500000.00')


def test_build_template_has_headers_only():
    content = build_template_xlsx()
    headers, rows = parse_xlsx(content)
    assert 'Código' in headers
    assert 'Quadra' in headers
    assert len(rows) == 0


def test_parse_xlsx_reads_rows():
    wb = Workbook()
    ws = wb.active
    ws.append(['Código', 'Quadra', 'Número', 'Tipo', 'Área', 'Preço Base', 'Estado', 'Observações'])
    ws.append(['VC-001', 'A', '1', 'Residencial', 300, 500000, 'Disponível', ''])
    buffer = BytesIO()
    wb.save(buffer)

    headers, rows = parse_xlsx(buffer.getvalue())
    assert len(headers) == 8
    assert len(rows) == 1
    assert rows[0]['Código'] == 'VC-001'
