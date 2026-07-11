from io import BytesIO
from typing import Any

from openpyxl import Workbook, load_workbook
from openpyxl.styles import Font

from app.modules.data_import.constants import LOT_IMPORT_TEMPLATE_HEADERS


def parse_xlsx(content: bytes) -> tuple[list[str], list[dict[str, Any]]]:
    """Lê ficheiro Excel e devolve cabeçalhos + linhas brutas."""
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


def build_template_xlsx() -> bytes:
    """Gera modelo Excel vazio (apenas cabeçalhos na folha de dados)."""
    wb = Workbook()
    ws = wb.active
    ws.title = 'Lotes'

    for col, header in enumerate(LOT_IMPORT_TEMPLATE_HEADERS, start=1):
        cell = ws.cell(row=1, column=col, value=header)
        cell.font = Font(bold=True)

    instructions = wb.create_sheet('Instruções')
    instructions['A1'] = 'Preencha uma linha por lote na folha «Lotes».'
    instructions['A2'] = 'Não altere os cabeçalhos da primeira linha.'

    buffer = BytesIO()
    wb.save(buffer)
    return buffer.getvalue()


def build_export_xlsx(rows: list[dict[str, Any]]) -> bytes:
    """Exporta lotes para Excel."""
    wb = Workbook()
    ws = wb.active
    ws.title = 'Lotes'

    headers = LOT_IMPORT_TEMPLATE_HEADERS
    for col, header in enumerate(headers, start=1):
        cell = ws.cell(row=1, column=col, value=header)
        cell.font = Font(bold=True)

    field_order = [
        'code',
        'block',
        'lot_number',
        'lot_type',
        'area',
        'price',
        'status',
        'notes',
    ]
    for row_data in rows:
        ws.append([row_data.get(f) for f in field_order])

    buffer = BytesIO()
    wb.save(buffer)
    return buffer.getvalue()
