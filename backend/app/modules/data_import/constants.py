"""Constantes e mapeamentos para importação de lotes."""

from enum import StrEnum


class LotImportField(StrEnum):
    CODE = 'code'
    BLOCK = 'block'
    LOT_NUMBER = 'lot_number'
    LOT_TYPE = 'lot_type'
    WIDTH = 'width'
    LENGTH = 'length'
    AREA = 'area'
    PRICE = 'price'
    STATUS = 'status'
    NOTES = 'notes'


LOT_IMPORT_FIELD_LABELS: dict[str, str] = {
    LotImportField.CODE: 'Código',
    LotImportField.BLOCK: 'Quadra',
    LotImportField.LOT_NUMBER: 'Número',
    LotImportField.LOT_TYPE: 'Tipo',
    LotImportField.WIDTH: 'Largura (m)',
    LotImportField.LENGTH: 'Comprimento (m)',
    LotImportField.AREA: 'Área',
    LotImportField.PRICE: 'Preço Base',
    LotImportField.STATUS: 'Estado',
    LotImportField.NOTES: 'Observações',
}

LOT_IMPORT_TEMPLATE_HEADERS: list[str] = list(LOT_IMPORT_FIELD_LABELS.values())

LOT_IMPORT_COLUMN_ALIASES: dict[str, list[str]] = {
    LotImportField.CODE: ['código', 'codigo', 'code', 'cod', 'id'],
    LotImportField.BLOCK: ['quadra', 'block', 'bloco', 'q'],
    LotImportField.LOT_NUMBER: ['número', 'numero', 'nº', 'no', 'lot_number', 'lote', 'numero lote'],
    LotImportField.LOT_TYPE: ['tipo', 'type', 'lot_type', 'tipologia'],
    LotImportField.WIDTH: ['largura', 'width', 'larg', 'frente'],
    LotImportField.LENGTH: ['comprimento', 'length', 'profundidade', 'depth', 'comp'],
    LotImportField.AREA: ['área', 'area', 'm2', 'm²', 'superficie', 'superfície'],
    LotImportField.PRICE: [
        'preço base',
        'preco base',
        'preço',
        'preco',
        'price',
        'valor',
        'preco_base',
    ],
    LotImportField.STATUS: ['estado', 'status', 'situacao', 'situação'],
    LotImportField.NOTES: ['observações', 'observacoes', 'notes', 'obs', 'notas'],
}

STATUS_ALIASES: dict[str, str] = {
    'disponivel': 'available',
    'disponível': 'available',
    'available': 'available',
    'livre': 'available',
    'reservado': 'reserved',
    'reserved': 'reserved',
    'vendido': 'sold',
    'sold': 'sold',
    'bloqueado': 'blocked',
    'blocked': 'blocked',
    'cancelado': 'cancelled',
    'cancelled': 'cancelled',
}

LOT_TYPE_ALIASES: dict[str, str] = {
    'residencial': 'residential',
    'residential': 'residential',
    'comercial': 'commercial',
    'commercial': 'commercial',
    'misto': 'mixed',
    'mixed': 'mixed',
    'industrial': 'industrial',
}

VALID_LOT_STATUSES = frozenset({'available', 'reserved', 'sold', 'blocked', 'cancelled'})
