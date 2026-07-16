import { describe, expect, it } from 'vitest'

import { formatMoney, formatSaleState, getSaleStepIndex, isDownPayment, paymentLabel, progressPercent } from './sale-utils'

describe('sale-utils', () => {
  it('returns step index for workflow states', () => {
    expect(getSaleStepIndex('reservation')).toBe(4)
    expect(getSaleStepIndex('completed')).toBe(12)
    expect(getSaleStepIndex('cancelled')).toBe(-1)
  })

  it('formats state labels', () => {
    expect(formatSaleState('paid_off')).toBe('Quitação')
  })

  it('labels payments', () => {
    expect(isDownPayment(null)).toBe(true)
    expect(paymentLabel(null)).toBe('Entrada')
    expect(paymentLabel(0)).toBe('Entrada')
    expect(paymentLabel(2)).toBe('Prestação 2')
  })

  it('calculates progress percent', () => {
    expect(progressPercent('lead')).toBeGreaterThan(0)
    expect(progressPercent('completed')).toBe(100)
  })

  it('formats money in Metical with Mt suffix', () => {
    expect(formatMoney(1_500_000)).toBe('1\u00a0500\u00a0000 Mt')
    expect(formatMoney(25_000)).toBe('25\u00a0000 Mt')
    expect(formatMoney('')).toBe('—')
  })
})
