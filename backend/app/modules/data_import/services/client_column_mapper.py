import re
from typing import Any

from app.modules.data_import.client_constants import (
    CLIENT_IMPORT_COLUMN_ALIASES,
    CLIENT_IMPORT_FIELD_LABELS,
    ClientImportField,
)


def _normalize_header(value: str) -> str:
    text = value.strip().lower()
    text = text.replace('_', ' ')
    return re.sub(r'\s+', ' ', text)


def auto_map_client_columns(headers: list[str]) -> dict[str, str | None]:
    mapping: dict[str, str | None] = {field: None for field in ClientImportField}
    used_headers: set[str] = set()

    for field in ClientImportField:
        aliases = {_normalize_header(a) for a in CLIENT_IMPORT_COLUMN_ALIASES[field]}
        aliases.add(_normalize_header(CLIENT_IMPORT_FIELD_LABELS[field]))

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


def normalize_phone(value: str | None) -> str | None:
    if not value:
        return None
    digits = re.sub(r'\D', '', value)
    return digits or None


def normalize_identity(value: str | None) -> str | None:
    if not value:
        return None
    return re.sub(r'\s+', '', value).lower()


def map_client_row(
    raw_row: dict[str, Any],
    column_mapping: dict[str, str | None],
) -> dict[str, Any]:
    result: dict[str, Any] = {'_row_number': raw_row.get('_row_number')}

    for field, header in column_mapping.items():
        if not header:
            result[field] = None
            continue
        raw = raw_row.get(header)
        if field == ClientImportField.EMAIL:
            text = _cell_str(raw)
            result[field] = text.lower() if text else None
        elif field == ClientImportField.PHONE:
            result[field] = _cell_str(raw)
        else:
            result[field] = _cell_str(raw)

    return result


def is_empty_client_row(mapped: dict[str, Any]) -> bool:
    keys = [f for f in ClientImportField]
    return all(mapped.get(k) in (None, '') for k in keys)
