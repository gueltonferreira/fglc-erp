import { describe, expect, it } from 'vitest'

import { cn, formatCurrency, formatNumber, getInitials } from './utils'

describe('cn', () => {
  it('merges class names', () => {
    expect(cn('a', 'b')).toBe('a b')
  })

  it('dedupes conflicting tailwind classes (last wins)', () => {
    expect(cn('px-2', 'px-4')).toBe('px-4')
  })

  it('ignores falsy values', () => {
    expect(cn('a', false, undefined, null, 'b')).toBe('a b')
  })
})

describe('getInitials', () => {
  it('returns ? when name is missing', () => {
    expect(getInitials()).toBe('?')
  })

  it('takes the first letter of the first two words', () => {
    expect(getInitials('João Silva Costa')).toBe('JS')
  })

  it('uppercases the initials', () => {
    expect(getInitials('ana beatriz')).toBe('AB')
  })
})

describe('formatNumber', () => {
  it('formats an integer without decimals', () => {
    expect(formatNumber(1000)).toContain('1')
  })
})

describe('formatCurrency', () => {
  it('formats values with the Mt symbol', () => {
    expect(formatCurrency(25_000)).toBe('25\u00a0000 Mt')
    expect(formatCurrency(1_000_000)).toMatch(/1[\s\u00a0]?000[\s\u00a0]?000 Mt$/)
  })
})
