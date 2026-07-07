from decimal import Decimal, InvalidOperation
import re
from typing import Any

from app.modules.data_import.constants import (
    LOT_IMPORT_COLUMN_ALIASES,
    LOT_IMPORT_FIELD_LABELS,
    LOT_TYPE_ALIASES,
    STATUS_ALIASES,
    VALID_LOT_STATUSES,
    LotImportField,
)


def _normalize_header(value: str) -> str:
    text = value.strip().lower()
    text = text.replace('_', ' ')
    return re.sub(r'\s+', ' ', text)


def auto_map_columns(headers: list[str]) -> dict[str, str | None]:
    """Mapeia cabeçalhos Excel para campos internos."""
    mapping: dict[str, str | None] = {field: None for field in LotImportField}
    used_headers: set[str] = set()

    for field in LotImportField:
        aliases = {_normalize_header(a) for a in LOT_IMPORT_COLUMN_ALIASES[field]}
        label = _normalize_header(LOT_IMPORT_FIELD_LABELS[field])
        aliases.add(label)

        for header in headers:
            if header in used_headers:
                continue
            normalized = _normalize_header(header)
            if normalized in aliases:
                mapping[field] = header
                used_headers.add(header)
                break

    return mapping


def _cell_str(value: Any) -> str | None:
    if value is None:
        return None
    text = str(value).strip()
    return text or None


def _parse_decimal(value: Any) -> Decimal | None:
    if value is None or str(value).strip() == '':
        return None
    if isinstance(value, (int, float)):
        return Decimal(str(value))
    text = str(value).strip().replace(' ', '')
    if ',' in text and '.' in text:
        text = text.replace('.', '').replace(',', '.')
    elif ',' in text:
        text = text.replace(',', '.')
    try:
        return Decimal(text)
    except InvalidOperation:
        return None


def map_row(raw_row: dict[str, Any], column_mapping: dict[str, str | None]) -> dict[str, Any]:
    """Converte uma linha bruta do Excel para campos normalizados."""
    result: dict[str, Any] = {'_row_number': raw_row.get('_row_number')}

    for field, header in column_mapping.items():
        if not header:
            result[field] = None
            continue
        raw = raw_row.get(header)
        if field in {LotImportField.AREA, LotImportField.PRICE}:
            result[field] = _parse_decimal(raw)
        elif field == LotImportField.STATUS:
            text = _cell_str(raw)
            if text:
                key = text.lower().strip()
                result[field] = STATUS_ALIASES.get(key, key)
            else:
                result[field] = None
        elif field == LotImportField.LOT_TYPE:
            text = _cell_str(raw)
            if text:
                key = text.lower().strip()
                result[field] = LOT_TYPE_ALIASES.get(key, key)
            else:
                result[field] = None
        else:
            result[field] = _cell_str(raw)

    return result


def is_empty_row(mapped: dict[str, Any]) -> bool:
    keys = [f for f in LotImportField]
    return all(mapped.get(k) in (None, '') for k in keys)
