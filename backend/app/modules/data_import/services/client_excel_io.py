from io import BytesIO

from openpyxl import Workbook
from openpyxl.styles import Font

from app.modules.data_import.client_constants import CLIENT_IMPORT_TEMPLATE_HEADERS


def build_client_template_xlsx() -> bytes:
    wb = Workbook()
    ws = wb.active
    ws.title = 'Clientes'

    for col, header in enumerate(CLIENT_IMPORT_TEMPLATE_HEADERS, start=1):
        cell = ws.cell(row=1, column=col, value=header)
        cell.font = Font(bold=True)

    instructions = wb.create_sheet('Instruções')
    instructions['A1'] = 'Preencha uma linha por cliente na folha «Clientes».'
    instructions['A2'] = 'Nome é obrigatório. Duplicados (BI, NUIT, telefone) são ignorados na importação.'

    buffer = BytesIO()
    wb.save(buffer)
    return buffer.getvalue()
