from decimal import Decimal

from app.modules.data_import.constants import LotImportField
from app.modules.data_import.services.column_mapper import map_row
from app.modules.data_import.services.lot_import_validator import LotImportValidator


def test_validate_row_requires_code():
    mapped = {
        LotImportField.CODE: None,
        LotImportField.BLOCK: 'A',
        LotImportField.LOT_NUMBER: '1',
        LotImportField.AREA: Decimal('100'),
        LotImportField.PRICE: Decimal('50000'),
        LotImportField.STATUS: 'available',
    }
    errors = LotImportValidator._validate_row(mapped, 2, {}, {}, set(), set())
    assert any(e.field == 'code' for e in errors)


def test_validate_row_rejects_non_positive_area():
    mapped = {
        LotImportField.CODE: 'VC-001',
        LotImportField.BLOCK: 'A',
        LotImportField.LOT_NUMBER: '1',
        LotImportField.AREA: Decimal('0'),
        LotImportField.PRICE: Decimal('50000'),
        LotImportField.STATUS: 'available',
    }
    errors = LotImportValidator._validate_row(mapped, 2, {}, {}, set(), set())
    assert any(e.field == 'area' for e in errors)


def test_validate_row_detects_duplicate_code_in_file():
    mapped = {
        LotImportField.CODE: 'VC-001',
        LotImportField.BLOCK: 'A',
        LotImportField.LOT_NUMBER: '2',
        LotImportField.AREA: Decimal('100'),
        LotImportField.PRICE: Decimal('50000'),
        LotImportField.STATUS: 'available',
    }
    seen = {'vc-001': 2}
    errors = LotImportValidator._validate_row(mapped, 5, seen, {}, set(), set())
    assert any('duplicado' in e.message.lower() for e in errors)


def test_map_row_normalizes_status():
    raw = {'_row_number': 3, 'Estado': 'Vendido'}
    mapped = map_row(raw, {'status': 'Estado'})
    assert mapped['status'] == 'sold'
