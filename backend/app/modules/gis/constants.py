"""Temas e estados GIS para lotes."""

from enum import StrEnum


class GisLotStatus(StrEnum):
    AVAILABLE = 'available'
    RESERVED = 'reserved'
    IN_PAYMENT = 'in_payment'
    SOLD = 'sold'
    CANCELLED = 'cancelled'
    BLOCKED = 'blocked'


GIS_STATUS_LABELS: dict[str, str] = {
    GisLotStatus.AVAILABLE: 'Disponível',
    GisLotStatus.RESERVED: 'Reservado',
    GisLotStatus.IN_PAYMENT: 'Em Pagamento',
    GisLotStatus.SOLD: 'Quitado',
    GisLotStatus.CANCELLED: 'Cancelado',
    GisLotStatus.BLOCKED: 'Bloqueado',
}

GIS_STATUS_THEME: dict[str, dict[str, str]] = {
    GisLotStatus.AVAILABLE: {
        'stroke': '#16a34a',
        'fill': '#22c55e',
        'fillOpacity': '0.45',
    },
    GisLotStatus.RESERVED: {
        'stroke': '#d97706',
        'fill': '#f59e0b',
        'fillOpacity': '0.5',
    },
    GisLotStatus.IN_PAYMENT: {
        'stroke': '#2563eb',
        'fill': '#3b82f6',
        'fillOpacity': '0.45',
    },
    GisLotStatus.SOLD: {
        'stroke': '#7c3aed',
        'fill': '#8b5cf6',
        'fillOpacity': '0.5',
    },
    GisLotStatus.CANCELLED: {
        'stroke': '#6b7280',
        'fill': '#9ca3af',
        'fillOpacity': '0.35',
    },
    GisLotStatus.BLOCKED: {
        'stroke': '#dc2626',
        'fill': '#ef4444',
        'fillOpacity': '0.4',
    },
}

GIS_LAYER_TYPES = ('lots', 'blocks', 'labels', 'grid')

SUPPORTED_GEOMETRY_FORMATS = ('geojson', 'svg', 'dxf')
