"""Constantes para importação em massa de clientes."""

from enum import StrEnum


class ClientImportField(StrEnum):
    FULL_NAME = 'full_name'
    PHONE = 'phone'
    DOCUMENT_NUMBER = 'document_number'
    TAX_NUMBER = 'tax_number'
    EMAIL = 'email'
    ADDRESS = 'address'
    NOTES = 'notes'


CLIENT_IMPORT_FIELD_LABELS: dict[str, str] = {
    ClientImportField.FULL_NAME: 'Nome',
    ClientImportField.PHONE: 'Telefone',
    ClientImportField.DOCUMENT_NUMBER: 'BI / ID',
    ClientImportField.TAX_NUMBER: 'NUIT',
    ClientImportField.EMAIL: 'Email',
    ClientImportField.ADDRESS: 'Morada',
    ClientImportField.NOTES: 'Observações',
}

CLIENT_IMPORT_TEMPLATE_HEADERS: list[str] = list(CLIENT_IMPORT_FIELD_LABELS.values())

CLIENT_IMPORT_COLUMN_ALIASES: dict[str, list[str]] = {
    ClientImportField.FULL_NAME: [
        'nome',
        'name',
        'cliente',
        'nome completo',
        'full name',
        'full_name',
    ],
    ClientImportField.PHONE: ['telefone', 'phone', 'tel', 'contacto', 'contato', 'celular'],
    ClientImportField.DOCUMENT_NUMBER: [
        'bi',
        'id',
        'documento',
        'bilhete',
        'nº bi',
        'no bi',
        'numero bi',
        'número bi',
        'document_number',
        'id/bi',
        'bi/id',
    ],
    ClientImportField.TAX_NUMBER: ['nuit', 'tax_number', 'contribuinte', 'número contribuinte'],
    ClientImportField.EMAIL: ['email', 'e-mail', 'correio'],
    ClientImportField.ADDRESS: ['morada', 'endereço', 'endereco', 'address', 'residencia'],
    ClientImportField.NOTES: ['observações', 'observacoes', 'notes', 'obs', 'notas'],
}
