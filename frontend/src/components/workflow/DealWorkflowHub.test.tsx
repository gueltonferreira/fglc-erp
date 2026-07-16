import { describe, expect, it } from 'vitest'
import {
  filterLotBlockers,
  findPendingDownPayment,
  resolveLinkedLotId,
} from '@/lib/workflow-guards'

describe('DealWorkflowHub re-exports', () => {
  it('keeps legacy helper exports available', () => {
    expect(resolveLinkedLotId('persisted', 'local')).toBe('persisted')
    expect(filterLotBlockers(['Associe um lote antes de reservar'], 'lot-1', false)).toEqual([])
    expect(
      findPendingDownPayment({
        id: 'c1',
        payments: [{ id: 'p1', installment_number: null, status: 'pending' }],
      } as never)?.id,
    ).toBe('p1')
  })
})
