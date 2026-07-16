import { describe, expect, it } from 'vitest'
import { formatLotArea } from '@/lib/lot-utils'
import { lotTooltipHtml } from '@/modules/gis/utils/lot-tooltip'
import type { GisLotObject } from '@/modules/gis/types/gis'

describe('lotTooltipHtml', () => {
  it('includes lot number, area, client and status', () => {
    const lot: GisLotObject = {
      id: '1',
      code: 'VC-Q01-001',
      lot_number: '001',
      block: 'Q01',
      polygon: null,
      polygon_wgs84: null,
      centroid: null,
      centroid_wgs84: null,
      width: '30',
      length: '40',
      area: '1200',
      status: 'reserved',
      deal_id: null,
      client_id: null,
      workflow_id: null,
      client_name: 'João Costa',
      price: '1000000',
      has_geometry: true,
    }
    const html = lotTooltipHtml(lot)
    expect(html).toContain('Lote 001')
    expect(html).toContain(formatLotArea('1200'))
    expect(html).toContain('João Costa')
    expect(html).toContain('Reservado')
  })
})
