import { describe, expect, it } from 'vitest'

import {
  canCreateContract,
  formatSaleState,
  getSaleStepIndex,
  paymentLabel,
  progressPercent,
} from './sale-utils'

describe('sale-utils', () => {
  it('returns step index for workflow states', () => {
    expect(getSaleStepIndex('reservation')).toBe(3)
    expect(getSaleStepIndex('completed')).toBe(10)
    expect(getSaleStepIndex('cancelled')).toBe(-1)
  })

  it('formats state labels', () => {
    expect(formatSaleState('paid_off')).toBe('Quitado')
  })

  it('labels payments', () => {
    expect(paymentLabel(0)).toBe('Entrada')
    expect(paymentLabel(2)).toBe('Prestação 2')
  })

  it('detects contract creation eligibility', () => {
    expect(canCreateContract('reservation')).toBe(true)
    expect(canCreateContract('lead')).toBe(false)
  })

  it('calculates progress percent', () => {
    expect(progressPercent('lead')).toBeGreaterThan(0)
    expect(progressPercent('completed')).toBe(100)
  })
})
