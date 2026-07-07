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
  it('returns theme for available status', () => {
    const t = themeForStatus('available')
    expect(t.fill).toBeTruthy()
    expect(t.stroke).toBeTruthy()
  })
})
