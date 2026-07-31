"""Parse lot import files (Excel or CSV) into raw tabular rows."""

from __future__ import annotations

import csv
from io import BytesIO, StringIO
from typing import Any

from openpyxl import load_workbook


def parse_tabular_file(content: bytes, filename: str) -> tuple[list[str], list[dict[str, Any]]]:
    """Read headers and data rows from `.xlsx` or `.csv`."""
    name = (filename or '').lower()
    if name.endswith('.csv'):
        return _parse_csv(content)
    if name.endswith('.xlsx'):
        return _parse_xlsx(content)
    raise ValueError('Formato não suportado. Use ficheiros .xlsx ou .csv')


def _parse_csv(content: bytes) -> tuple[list[str], list[dict[str, Any]]]:
    text = content.decode('utf-8-sig')
    reader = csv.reader(StringIO(text))
    try:
        header_row = next(reader)
    except StopIteration:
        raise ValueError('Ficheiro CSV vazio') from None

    headers = [str(h).strip() if h is not None else '' for h in header_row]
    if not any(headers):
        raise ValueError('Cabeçalhos não encontrados na primeira linha')

    raw_rows: list[dict[str, Any]] = []
    for row_idx, row in enumerate(reader, start=2):
        row_dict: dict[str, Any] = {'_row_number': row_idx}
        has_data = False
        for col_idx, header in enumerate(headers):
            if not header:
                continue
            value = row[col_idx] if col_idx < len(row) else None
            if value is not None and str(value).strip() != '':
                has_data = True
            row_dict[header] = value
        if has_data:
            raw_rows.append(row_dict)
    return headers, raw_rows


def _parse_xlsx(content: bytes) -> tuple[list[str], list[dict[str, Any]]]:
    wb = load_workbook(BytesIO(content), read_only=True, data_only=True)
    ws = wb.active
    if ws is None:
        raise ValueError('Ficheiro Excel sem folha activa')

    rows_iter = ws.iter_rows(values_only=True)
    try:
        header_row = next(rows_iter)
    except StopIteration:
        raise ValueError('Ficheiro Excel vazio') from None

    headers = [str(h).strip() if h is not None else '' for h in header_row]
    if not any(headers):
        raise ValueError('Cabeçalhos não encontrados na primeira linha')

    raw_rows: list[dict[str, Any]] = []
    for row_idx, row in enumerate(rows_iter, start=2):
        row_dict: dict[str, Any] = {'_row_number': row_idx}
        has_data = False
        for col_idx, header in enumerate(headers):
            if not header:
                continue
            value = row[col_idx] if col_idx < len(row) else None
            if value is not None and str(value).strip() != '':
                has_data = True
            row_dict[header] = value
        if has_data:
            raw_rows.append(row_dict)

    wb.close()
    return headers, raw_rows
