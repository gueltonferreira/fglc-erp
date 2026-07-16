import { describe, expect, it } from 'vitest'
import {
  buildLotInfoLines,
  calculateLotAreaFromDimensions,
  extractDimensionsFromCoordinates,
  formatLotArea,
  formatLotDimensionLine,
  formatLotDimensions,
  formatLotDimensionsPrimary,
  formatLotReference,
  hasLotDimensions,
  resolveLotDimensions,
} from '@/lib/lot-utils'

describe('lot-utils', () => {
  it('formats lot reference with registry number when present', () => {
    expect(
      formatLotReference({
        registry_number: 'REF-2026-001',
        development_code: 'VC',
        block: 'A',
        lot_number: '12',
      }),
    ).toBe('REF-2026-001')
  })

  it('formats lot reference from development, block and number', () => {
    expect(
      formatLotReference({
        registry_number: null,
        development_code: 'VC',
        block: 'B',
        lot_number: '45',
      }),
    ).toBe('VC · Quadra B · Lote 45')
  })

  it('formats 30×40 lot correctly', () => {
    const lot = { width: 30, length: 40, area: 1200 }
    expect(formatLotDimensionLine(lot)).toBe('30 × 40 m')
    expect(formatLotDimensions(lot)).toBe('30 × 40 m (1 200 m²)')
    expect(formatLotDimensionsPrimary(lot)).toBe('30 × 40 m')
  })

  it('formats 20×46 lot correctly', () => {
    const lot = { width: 20, length: 46, area: 920 }
    expect(formatLotDimensionLine(lot)).toBe('20 × 46 m')
    expect(formatLotDimensions(lot)).toBe('20 × 46 m (920 m²)')
  })

  it('calculates area from dimensions', () => {
    expect(calculateLotAreaFromDimensions(30, 40)).toBe(1200)
    expect(calculateLotAreaFromDimensions(20, 46)).toBe(920)
  })

  it('handles irregular lot with area only', () => {
    const lot = { area: 850 }
    expect(formatLotDimensionLine(lot)).toBeNull()
    expect(formatLotDimensions(lot)).toBe('850 m²')
    expect(hasLotDimensions(lot)).toBe(false)
  })

  it('extracts dimensions from coordinates metadata', () => {
    expect(
      resolveLotDimensions({
        area: 1200,
        coordinates: { width: 30, length: 40 },
      }),
    ).toEqual({ width: 30, length: 40 })
  })

  it('extracts dimensions from rectangular polygon', () => {
    const coordinates = {
      geometry: {
        type: 'Polygon',
        coordinates: [
          [
            [0, 0],
            [30, 0],
            [30, 40],
            [0, 40],
            [0, 0],
          ],
        ],
      },
    }
    expect(extractDimensionsFromCoordinates(coordinates)).toEqual({ width: 30, length: 40 })
  })

  it('builds professional lot info card lines', () => {
    const lines = buildLotInfoLines({
      lot_number: '125',
      development_code: 'VC',
      development_name: 'Vila Cumbula',
      width: 30,
      length: 40,
      area: 1200,
      status: 'available',
    })
    expect(lines).toEqual([
      { label: 'Lote', value: 'VC-125' },
      { label: 'Dimensão', value: '30 × 40 m' },
      { label: 'Área', value: '1 200 m²' },
      { label: 'Estado', value: 'Disponível' },
      { label: 'Empreendimento', value: 'Vila Cumbula' },
    ])
  })

  it('never shows only m² when width and length exist', () => {
    const lot = { width: 30, length: 40, area: 1200 }
    const primary = formatLotDimensionsPrimary(lot)
    expect(primary).not.toMatch(/^\d[\d\s]*m²$/)
    expect(primary).toContain('×')
  })

  it('formats area independently', () => {
    expect(formatLotArea(1200)).toBe('1 200 m²')
  })
})

describe('lot dimension regression guard', () => {
  const dimensionalLots = [
    { width: 30, length: 40, area: 1200 },
    { width: 15, length: 30, area: 450 },
    { width: 20, length: 46, area: 920 },
    { width: '30', length: '40', area: '1200' },
  ]

  it.each(dimensionalLots)('primary display uses dimensions, not area-only (%o)', (lot) => {
    const display = formatLotDimensionsPrimary(lot)
    expect(display).toContain('×')
    expect(display).toContain('m')
    expect(display).not.toMatch(/^\d[\d\s]*m²$/)
  })
})
