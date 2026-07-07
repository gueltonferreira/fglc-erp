import type { GisStatusThemeItem } from '@/modules/gis/types/gis'

export const GIS_STATUS_LABELS: Record<string, string> = {
  available: 'Disponível',
  reserved: 'Reservado',
  in_payment: 'Em Pagamento',
  sold: 'Quitado',
  cancelled: 'Cancelado',
  blocked: 'Bloqueado',
}

export const DEFAULT_GIS_THEME: Record<string, { stroke: string; fill: string; fillOpacity: string }> = {
  available: { stroke: '#16a34a', fill: '#22c55e', fillOpacity: '0.45' },
  reserved: { stroke: '#d97706', fill: '#f59e0b', fillOpacity: '0.5' },
  in_payment: { stroke: '#2563eb', fill: '#3b82f6', fillOpacity: '0.45' },
  sold: { stroke: '#7c3aed', fill: '#8b5cf6', fillOpacity: '0.5' },
  cancelled: { stroke: '#6b7280', fill: '#9ca3af', fillOpacity: '0.35' },
  blocked: { stroke: '#dc2626', fill: '#ef4444', fillOpacity: '0.4' },
}

export function themeForStatus(
  status: string,
  theme: GisStatusThemeItem[] = []
): { stroke: string; fill: string; fillOpacity: string } {
  const fromApi = theme.find((t) => t.status === status)
  if (fromApi) {
    return {
      stroke: fromApi.stroke,
      fill: fromApi.fill,
      fillOpacity: fromApi.fill_opacity,
    }
  }
  return DEFAULT_GIS_THEME[status] ?? DEFAULT_GIS_THEME.available
}

export const GIS_FILTER_STATUSES = [
  'available',
  'reserved',
  'in_payment',
  'sold',
  'cancelled',
  'blocked',
] as const
