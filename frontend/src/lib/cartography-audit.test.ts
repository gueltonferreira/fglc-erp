import { describe, expect, it, beforeEach, vi } from 'vitest'
import {
  countValidated,
  emptyChecklist,
  upsertReview,
  type AuditStore,
} from '@/lib/cartography-audit'

describe('cartography-audit', () => {
  beforeEach(() => {
    vi.stubGlobal('localStorage', {
      store: {} as Record<string, string>,
      getItem(key: string) {
        return this.store[key] ?? null
      },
      setItem(key: string, value: string) {
        this.store[key] = value
      },
    })
    vi.stubGlobal('URL', {
      createObjectURL: vi.fn(() => 'blob:mock'),
      revokeObjectURL: vi.fn(),
    })
    document.createElement = vi.fn(() => ({
      click: vi.fn(),
      href: '',
      download: '',
    })) as unknown as typeof document.createElement
  })

  it('upsertReview substitui revisão existente', () => {
    const store: AuditStore = { version: 1, development: 'Vila Cumbula', total_lots: 759, reviews: [] }
    const review = {
      lot: 235,
      validated: true,
      reviewer: 'admin@fglc.com',
      date: '2026-07-11T00:00:00Z',
      notes: 'ok',
      checklist: { ...emptyChecklist(), position: true, numbering: true, boundaries: true, street: true },
    }
    const next = upsertReview(store, review)
    expect(next.reviews).toHaveLength(1)
    expect(next.reviews[0].lot).toBe(235)
    expect(countValidated(next)).toBe(1)
  })
})
