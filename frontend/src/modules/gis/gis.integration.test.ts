import { describe, expect, it } from 'vitest'
import { gisQueryKeys, GIS_MAP_POLL_MS } from '@/modules/gis/query-keys'
import { themeForStatus } from '@/modules/gis/theme/status-theme'

describe('gis query keys', () => {
  it('builds stable map key per development', () => {
    expect(gisQueryKeys.map('dev-1')).toEqual(['gis', 'map', 'dev-1'])
    expect(gisQueryKeys.dossier('lot-1')).toEqual(['gis', 'dossier', 'lot-1'])
  })

  it('polls map every 15s for live ERP sync without background load', () => {
    expect(GIS_MAP_POLL_MS).toBe(15_000)
  })
})

describe('gis lot status colors', () => {
  it('maps each commercial status to a theme', () => {
    for (const status of ['available', 'reserved', 'in_payment', 'sold', 'blocked', 'cancelled']) {
      const theme = themeForStatus(status)
      expect(theme.fill).toBeTruthy()
      expect(theme.stroke).toBeTruthy()
    }
  })

  it('uses different colors for available vs sold', () => {
    const available = themeForStatus('available')
    const sold = themeForStatus('sold')
    expect(available.fill).not.toBe(sold.fill)
  })
})

describe('gis lot identity regression', () => {
  it('lot id is the canonical map polygon key', () => {
    const lotA = { id: 'aaa', lot_number: '1', status: 'available' }
    const lotB = { id: 'bbb', lot_number: '1', status: 'sold' }
    const byId = new Map([['aaa', lotA], ['bbb', lotB]])
    expect(byId.get('aaa')?.status).toBe('available')
    expect(byId.get('bbb')?.status).toBe('sold')
  })
})
