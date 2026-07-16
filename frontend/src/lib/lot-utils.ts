import { formatMoney } from '@/lib/sale-utils'
import { LOT_STATUS_LABELS, LOT_TYPE_LABELS } from '@/types/lot'

/** Campos mínimos para formatação de dimensões/área de lote. */
export interface LotDimensionInput {
  area: string | number
  width?: string | number | null
  length?: string | number | null
  coordinates?: Record<string, unknown> | null
  lot_type?: string
}

export interface ResolvedLotDimensions {
  width: number | null
  length: number | null
}

function parsePositive(value: string | number | null | undefined): number | null {
  if (value === null || value === undefined || value === '') return null
  const parsed = Number(value)
  if (!Number.isFinite(parsed) || parsed <= 0) return null
  return parsed
}

function formatLotNumber(value: number): string {
  if (Number.isInteger(value)) {
    return value.toString().replace(/\B(?=(\d{3})+(?!\d))/g, ' ')
  }
  const fixed = value.toFixed(2).replace(/\.?0+$/, '')
  const [intPart, decPart] = fixed.split('.')
  const formattedInt = intPart.replace(/\B(?=(\d{3})+(?!\d))/g, ' ')
  return decPart ? `${formattedInt},${decPart}` : formattedInt
}

function formatDimensionValue(value: number): string {
  if (Number.isInteger(value)) return formatLotNumber(value)
  return formatLotNumber(Number(value.toFixed(2)))
}

function edgeLength(a: number[], b: number[]): number {
  const dx = b[0] - a[0]
  const dy = b[1] - a[1]
  return Math.hypot(dx, dy)
}

/** Extrai largura/comprimento de metadados ou polígono rectangular. */
export function extractDimensionsFromCoordinates(
  coordinates: Record<string, unknown> | null | undefined,
): ResolvedLotDimensions {
  if (!coordinates || typeof coordinates !== 'object') {
    return { width: null, length: null }
  }

  const width = parsePositive(coordinates.width as string | number | null | undefined)
  const length = parsePositive(coordinates.length as string | number | null | undefined)
  if (width && length) return { width, length }

  const geometry = coordinates.geometry as { type?: string; coordinates?: number[][][] } | undefined
  if (!geometry || geometry.type !== 'Polygon' || !geometry.coordinates?.[0]) {
    return { width: null, length: null }
  }

  const ring = geometry.coordinates[0]
  const points = ring.filter((point) => Array.isArray(point) && point.length >= 2)
  if (points.length < 4) return { width: null, length: null }

  const uniquePoints: Array<[number, number]> = []
  for (const point of points) {
    const key: [number, number] = [Number(point[0].toFixed(4)), Number(point[1].toFixed(4))]
    const last = uniquePoints[uniquePoints.length - 1]
    if (!last || last[0] !== key[0] || last[1] !== key[1]) {
      uniquePoints.push(key)
    }
  }
  if (
    uniquePoints.length > 1 &&
    uniquePoints[0][0] === uniquePoints[uniquePoints.length - 1][0] &&
    uniquePoints[0][1] === uniquePoints[uniquePoints.length - 1][1]
  ) {
    uniquePoints.pop()
  }

  if (uniquePoints.length !== 4) return { width: null, length: null }

  const first = edgeLength(uniquePoints[0], uniquePoints[1])
  const second = edgeLength(uniquePoints[1], uniquePoints[2])
  if (first <= 0 || second <= 0) return { width: null, length: null }

  return { width: first, length: second }
}

export function resolveLotDimensions(lot: LotDimensionInput): ResolvedLotDimensions {
  const width = parsePositive(lot.width)
  const length = parsePositive(lot.length)
  if (width && length) return { width, length }
  return extractDimensionsFromCoordinates(lot.coordinates)
}

export function hasLotDimensions(lot: LotDimensionInput): boolean {
  const { width, length } = resolveLotDimensions(lot)
  return Boolean(width && length)
}

export function calculateLotAreaFromDimensions(width: number, length: number): number {
  return Number((width * length).toFixed(2))
}

export function formatLotArea(area: string | number): string {
  const parsed = parsePositive(area)
  if (!parsed) return '—'
  return `${formatLotNumber(parsed)} m²`
}

/** Linha principal: "30 × 40 m". Retorna null para lotes irregulares. */
export function formatLotDimensionLine(lot: LotDimensionInput): string | null {
  const { width, length } = resolveLotDimensions(lot)
  if (!width || !length) return null
  return `${formatDimensionValue(width)} × ${formatDimensionValue(length)} m`
}

/**
 * Apresentação padrão do ERP:
 * - com dimensões: "30 × 40 m (1 200 m²)"
 * - irregular: apenas "850 m²"
 */
export function formatLotDimensions(lot: LotDimensionInput, includeArea = true): string {
  const dimensionLine = formatLotDimensionLine(lot)
  const areaText = formatLotArea(lot.area)
  if (dimensionLine) {
    return includeArea ? `${dimensionLine} (${areaText})` : dimensionLine
  }
  return areaText
}

/** Dimensão principal sem área — usar em colunas compactas. */
export function formatLotDimensionsPrimary(lot: LotDimensionInput): string {
  return formatLotDimensionLine(lot) ?? formatLotArea(lot.area)
}

export function formatLotReference(
  lot: {
    lot_number: string
    registry_number?: string | null
    development_code?: string | null
    block?: string | null
  },
): string {
  if (lot.registry_number?.trim()) return lot.registry_number.trim()
  const parts = [
    lot.development_code,
    lot.block ? `Quadra ${lot.block}` : null,
    `Lote ${lot.lot_number}`,
  ].filter(Boolean)
  return parts.join(' · ')
}

export function formatLotStatus(status: string): string {
  return LOT_STATUS_LABELS[status] ?? status
}

export function formatLotPrice(price: string | number): string {
  return formatMoney(price)
}

export function formatLotType(lotType: string | undefined): string {
  if (!lotType) return '—'
  return LOT_TYPE_LABELS[lotType] ?? lotType
}

export interface LotInfoCardData extends LotDimensionInput {
  lot_number: string
  block?: string | null
  registry_number?: string | null
  development_code?: string | null
  development_name?: string | null
  status: string
}

/** Cartão profissional de identificação do lote (padrão comercial MZ). */
export function buildLotInfoLines(lot: LotInfoCardData): Array<{ label: string; value: string }> {
  const lotLabel =
    lot.registry_number?.trim() ||
    [lot.development_code, lot.lot_number].filter(Boolean).join('-') ||
    lot.lot_number

  const lines: Array<{ label: string; value: string }> = [
    { label: 'Lote', value: lotLabel },
  ]

  const dimensionLine = formatLotDimensionLine(lot)
  if (dimensionLine) {
    lines.push({ label: 'Dimensão', value: dimensionLine })
    lines.push({ label: 'Área', value: formatLotArea(lot.area) })
  } else {
    lines.push({ label: 'Área', value: formatLotArea(lot.area) })
  }

  lines.push({ label: 'Estado', value: formatLotStatus(lot.status) })

  if (lot.development_name) {
    lines.push({ label: 'Empreendimento', value: lot.development_name })
  }

  return lines
}
