import type { GisStatusThemeItem } from '@/modules/gis/types/gis'

export const GIS_STATUS_LABELS: Record<string, string> = {
  available: 'Disponível',
  reserved: 'Reservado',
  in_payment: 'Negociação',
  sold: 'Quitado',
  cancelled: 'Cancelado',
  blocked: 'Bloqueado',
}

export const DEFAULT_GIS_THEME: Record<string, { stroke: string; fill: string; fillOpacity: string }> = {
  available: { stroke: '#16a34a', fill: '#22c55e', fillOpacity: '0.45' },
  reserved: { stroke: '#ca8a04', fill: '#eab308', fillOpacity: '0.5' },
  in_payment: { stroke: '#2563eb', fill: '#3b82f6', fillOpacity: '0.5' },
  sold: { stroke: '#dc2626', fill: '#ef4444', fillOpacity: '0.5' },
  cancelled: { stroke: '#6b7280', fill: '#9ca3af', fillOpacity: '0.35' },
  blocked: { stroke: '#dc2626', fill: '#ef4444', fillOpacity: '0.4' },
}

/** Paleta operacional oficial — sincronizada com backend GIS. */
export const OFFICIAL_GIS_COLORS: Record<string, string> = {
  available: '#22c55e',
  reserved: '#eab308',
  in_payment: '#3b82f6',
  sold: '#ef4444',
  cancelled: '#9ca3af',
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

/** Rótulo complementar do workflow comercial (sem alterar status do lote). */
export function workflowStatusHint(
  workflowState: string | null | undefined,
  lotStatus: string,
): string | null {
  if (!workflowState) return null
  const map: Record<string, string> = {
    RESERVATION: 'Reservado (workflow)',
    CONTRACT_SIGNED: 'Em contrato',
    IN_PAYMENT: 'Pago parcialmente',
    PAID_OFF: 'Quitado',
    DELIVERED: 'Entregue',
    CANCELLED: 'Cancelado',
  }
  if (map[workflowState]) return map[workflowState]
  if (lotStatus === 'sold') return 'Vendido'
  return workflowState
}
