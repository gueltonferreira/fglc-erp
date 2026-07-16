import { formatLotArea } from '@/lib/lot-utils'
import { GIS_STATUS_LABELS } from '@/modules/gis/theme/status-theme'
import type { GisLotObject } from '@/modules/gis/types/gis'

export function lotTooltipHtml(lot: GisLotObject): string {
  const status = GIS_STATUS_LABELS[lot.status] ?? lot.status
  const client = lot.client_name?.trim() || '—'
  const area = lot.area != null && lot.area !== '' ? formatLotArea(lot.area) : '—'
  const block = lot.block ? ` · ${lot.block}` : ''
  return `
    <div style="font-family:system-ui,sans-serif;font-size:12px;line-height:1.45;min-width:140px;padding:2px 0">
      <div style="font-weight:600;font-size:13px">Lote ${lot.lot_number}${block}</div>
      <div>Área: ${area}</div>
      <div>Cliente: ${escapeHtml(client)}</div>
      <div>Estado: ${escapeHtml(status)}</div>
    </div>
  `
}

function escapeHtml(value: string): string {
  return value
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
}
