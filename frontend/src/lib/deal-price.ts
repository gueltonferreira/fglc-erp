/** Desvio >20% face ao preço de catálogo do lote exige confirmação explícita. */
export const SIGNIFICANT_DEVIATION_RATIO = 0.2

export function isSignificantPriceDeviation(
  lotPrice: number | null | undefined,
  dealPrice: number,
): boolean {
  if (lotPrice == null || lotPrice <= 0 || !Number.isFinite(dealPrice)) return false
  return Math.abs(dealPrice - lotPrice) > lotPrice * SIGNIFICANT_DEVIATION_RATIO
}

export function isSignificantDeviationError(detail: unknown): boolean {
  const text = typeof detail === 'string' ? detail : ''
  return (
    text.includes('20%') ||
    text.includes('confirm_significant_deviation') ||
    text.toLowerCase().includes('difere mais de')
  )
}
