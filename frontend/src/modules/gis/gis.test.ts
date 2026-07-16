import { describe, expect, it } from 'vitest'
import { boundsToViewBox, polygonToPoints } from '@/modules/gis/utils/geometry'
import { themeForStatus } from '@/modules/gis/theme/status-theme'

describe('gis geometry', () => {
  it('converts polygon ring to SVG points', () => {
    expect(polygonToPoints([[0, 0], [10, 5]])).toBe('0,0 10,5')
  })

  it('builds viewBox from bounds', () => {
    expect(boundsToViewBox({ min_x: 0, min_y: 0, max_x: 100, max_y: 50 }, 0)).toBe(
      '0 0 100 50'
    )
  })
})

describe('gis theme', () => {
  it('returns official palette for operational statuses', () => {
    expect(themeForStatus('available').fill).toBe('#22c55e')
    expect(themeForStatus('reserved').fill).toBe('#eab308')
    expect(themeForStatus('in_payment').fill).toBe('#3b82f6')
    expect(themeForStatus('sold').fill).toBe('#ef4444')
    expect(themeForStatus('cancelled').fill).toBe('#9ca3af')
  })
})
