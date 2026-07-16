import { describe, expect, it } from 'vitest'
import {
  FULL_CASH_PATH,
  PARTIAL_PATH,
  resolvePaymentPath,
  shouldShowInstallmentUi,
  workflowStepsForPath,
} from '@/lib/workflow-path'
import type { WorkflowInstance } from '@/types/workflow'

function workflow(overrides: Partial<WorkflowInstance> = {}): WorkflowInstance {
  return {
    id: 'wf-1',
    reference_number: 'WF-001',
    workflow_type: 'sale_lot',
    current_state: 'reservation',
    current_state_label: 'Reserva',
    subject_type: 'lead',
    subject_id: 'lead-1',
    lead_id: 'lead-1',
    client_id: 'client-1',
    lot_id: 'lot-1',
    development_id: 'dev-1',
    owner_id: null,
    owner_name: null,
    started_by_id: null,
    version: 1,
    completed_at: null,
    cancelled_at: null,
    cancelled_reason: null,
    created_at: '2026-01-01T00:00:00Z',
    updated_at: '2026-01-01T00:00:00Z',
    transitions: [],
    ...overrides,
  }
}

describe('workflow-path', () => {
  it('keeps partial path unchanged', () => {
    expect(workflowStepsForPath('partial')).toEqual(PARTIAL_PATH)
    expect(PARTIAL_PATH).toContain('entrada_recebida')
    expect(PARTIAL_PATH).toContain('payment_plan')
  })

  it('defines full cash path without installment states', () => {
    expect(workflowStepsForPath('full_cash')).toEqual(FULL_CASH_PATH)
    expect(FULL_CASH_PATH).not.toContain('entrada_recebida')
    expect(FULL_CASH_PATH).not.toContain('payment_plan')
    expect(FULL_CASH_PATH).not.toContain('in_payment')
  })

  it('detects full cash from reservation to paid_off transition', () => {
    const path = resolvePaymentPath(
      workflow({
        transitions: [
          {
            id: 't1',
            from_state: 'reservation',
            to_state: 'paid_off',
            user_id: null,
            user_name: null,
            transitioned_at: '2026-01-02T00:00:00Z',
            observations: null,
            location_label: null,
            latitude: null,
            longitude: null,
            document_ids: [],
            metadata_json: null,
          },
        ],
        current_state: 'contract_signed',
      }),
      { sale_modality: 'cash' } as never,
    )
    expect(path).toBe('full_cash')
  })

  it('hides installment UI on full cash path', () => {
    expect(shouldShowInstallmentUi('full_cash', 'reservation')).toBe(false)
    expect(shouldShowInstallmentUi('full_cash', 'paid_off')).toBe(false)
    expect(shouldShowInstallmentUi('partial', 'payment_plan')).toBe(true)
  })

  it('never assigns full cash when partial-only state is active', () => {
    expect(
      resolvePaymentPath(workflow({ current_state: 'payment_plan' }), {
        sale_modality: 'cash',
      } as never),
    ).toBe('partial')
  })
})
