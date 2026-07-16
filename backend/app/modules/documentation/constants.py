"""Tipos e estados da documentação comercial e serviços pós-venda."""

SALE_DOCUMENT_TYPES: dict[str, str] = {
    'reservation': 'Documento de Reserva',
    'contract': 'Contrato',
    'final_receipt': 'Recibo',
    'settlement_declaration': 'Declaração',
    'delivery_act': 'Auto de Entrega',
    'desanexacao': 'Desanexação',
    'duat': 'DUAT',
    'lot_plan': 'Planta',
    'other': 'Outro',
}

ALLOWED_DOCUMENT_UPLOAD_MIME: frozenset[str] = frozenset({
    'application/pdf',
    'image/jpeg',
    'image/png',
})

ALLOWED_DOCUMENT_UPLOAD_EXTENSIONS: frozenset[str] = frozenset({
    '.pdf',
    '.jpg',
    '.jpeg',
    '.png',
})

SALE_DOCUMENT_STATUSES: dict[str, str] = {
    'draft': 'Rascunho',
    'issued': 'Emitido',
    'reissued': 'Reemitido',
    'cancelled': 'Cancelado',
}

POST_SALE_SERVICE_TYPES: dict[str, str] = {
    'duat': 'DUAT',
    'desanexacao': 'Desanexação',
    'titular_change': 'Alteração de Titular',
    'averbacao': 'Averbação',
    'certidao': 'Certidão',
    'segunda_via': 'Segunda Via',
    'procuracao': 'Procuração',
    'other': 'Outro',
}

POST_SALE_SERVICE_STATUSES: dict[str, str] = {
    'registered': 'Registado',
    'requested': 'Solicitado',
    'pending_payment': 'Aguarda Pagamento',
    'in_progress': 'Em Execução',
    'completed': 'Concluído',
    'cancelled': 'Cancelado',
}
