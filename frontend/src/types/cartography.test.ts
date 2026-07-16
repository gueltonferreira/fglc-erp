import { describe, expect, it } from 'vitest'
import { georefToSvgMatrix } from '@/types/cartography'

describe('georefToSvgMatrix', () => {
  it('inverte a transformação afim px→UTM para sobreposição SVG', () => {
    const georef = {
      crs: 'EPSG:32737',
      affine_pixel_to_utm: {
        easting: { a: 0.25, b: 0, tx: 455335.5 },
        northing: { c: 0, d: -0.45, ty: 7116713.95 },
      },
    }
    const matrix = georefToSvgMatrix(georef)
    expect(matrix).toMatch(/^matrix\(/)
    expect(matrix).toContain('4')
    expect(matrix).toContain('-2.222')
  })
})
