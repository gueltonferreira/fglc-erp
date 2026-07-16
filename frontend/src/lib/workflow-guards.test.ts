import { describe, expect, it } from 'vitest'
import type { Contract, Payment, SaleDetail } from '@/types/sales'
import type { WorkflowCommand } from '@/types/workflow'
import {
  canAdvanceWorkflow,
  filterLotBlockers,
  findPendingDownPayment,
  isPrimaryActionDisabled,
  isWorkflowSynchronized,
  resolveLinkedLotId,
  resolvePrimaryWorkflowAction,
  type WorkflowSnapshot,
} from '@/lib/workflow-guards'

function buildSnapshot(overrides: Partial<WorkflowSnapshot> & { sale?: Partial<SaleDetail> } = {}): WorkflowSnapshot {
  const sale: SaleDetail = {
    workflow: {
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
      ...(overrides.sale?.workflow ?? {}),
    },
    contract: overrides.sale?.contract ?? null,
    summary: overrides.sale?.summary ?? null,
  }

  const command: WorkflowCommand = {
    workflow_id: 'wf-1',
    current_state: sale.workflow.current_state,
    current_state_label: sale.workflow.current_state_label,
    action_label: 'Receber Entrada',
    can_advance: true,
    requires_payload: 'contract_payment',
    blockers: [],
    next_state: 'entrada_recebida',
    required_permission: 'workflow.sales.transition.financial',
    ...(overrides.command ?? {}),
  }

  return { sale, command }
}

const pendingDownContract = {
  id: 'contract-1',
  payments: [
    { id: 'p1', installment_number: null, status: 'pending' } as Payment,
    { id: 'p2', installment_number: 1, status: 'pending' } as Payment,
  ],
} as Contract

describe('workflow-guards lot association', () => {
  it('prefers persisted workflow lot over local selection', () => {
    expect(resolveLinkedLotId('persisted-lot', 'local-lot')).toBe('persisted-lot')
  })

  it('hides lot association blocker when lot is linked', () => {
    expect(
      filterLotBlockers(['Associe um lote antes de reservar', 'Outro bloqueio'], 'lot-1', false),
    ).toEqual(['Outro bloqueio'])
  })
})

describe('canAdvanceWorkflow reservation regression shield', () => {
  it('blocks bare advance when down payment is unpaid', () => {
    const snapshot = buildSnapshot({
      sale: { contract: pendingDownContract, summary: { down_payment_paid: false } as SaleDetail['summary'] },
    })

    const decision = canAdvanceWorkflow(snapshot, {})
    expect(decision.allowed).toBe(false)
    expect(decision.reason).toBe('reservation_down_payment_unpaid')
  })

  it('allows bare advance only when down payment is paid', () => {
    const snapshot = buildSnapshot({
      sale: {
        contract: pendingDownContract,
        summary: { down_payment_paid: true } as SaleDetail['summary'],
      },
    })

    expect(canAdvanceWorkflow(snapshot, {}).allowed).toBe(true)
  })

  it('blocks payment payload — Sales never registers payments directly', () => {
    const snapshot = buildSnapshot()
    const decision = canAdvanceWorkflow(snapshot, {
      contract: { sale_modality: 'installment', down_payment: 1000, installment_count: 12 },
      payment: { amount_paid: 1000, payment_method: 'numerario' },
    })
    expect(decision.allowed).toBe(false)
    expect(decision.reason).toBe('reservation_down_payment_unpaid')
  })

  it('blocks bare payment payload without directing through Finance Task', () => {
    const snapshot = buildSnapshot({
      sale: {
        contract: pendingDownContract,
        summary: { down_payment_paid: false } as SaleDetail['summary'],
      },
    })

    const decision = canAdvanceWorkflow(snapshot, {
      payment: { amount_paid: 1000, payment_method: 'numerario' },
    })
    expect(decision.allowed).toBe(false)
    expect(decision.reason).toBe('reservation_down_payment_unpaid')
  })

  it('blocks advance when command and sale states diverge (stale cache)', () => {
    const snapshot = buildSnapshot({
      sale: { workflow: { current_state: 'reservation' } as SaleDetail['workflow'] },
      command: { current_state: 'entrada_recebida' },
    })

    const decision = canAdvanceWorkflow(snapshot, {})
    expect(decision.allowed).toBe(false)
    expect(decision.reason).toBe('workflow_not_synchronized')
  })
})

describe('resolvePrimaryWorkflowAction', () => {
  it('opens contract form when reservation has no contract', () => {
    const action = resolvePrimaryWorkflowAction(buildSnapshot())
    expect(action.type).toBe('open_contract_form')
  })

  it('creates finance handoff when contract exists and entrada is unpaid', () => {
    const action = resolvePrimaryWorkflowAction(
      buildSnapshot({
        sale: {
          contract: pendingDownContract,
          summary: { down_payment_paid: false } as SaleDetail['summary'],
        },
      }),
    )
    expect(action.type).toBe('create_finance_handoff')
  })

  it('never opens legacy Sales payment form', () => {
    const action = resolvePrimaryWorkflowAction(
      buildSnapshot({
        sale: {
          contract: pendingDownContract,
          summary: { down_payment_paid: false } as SaleDetail['summary'],
        },
      }),
    )
    expect(action.type).not.toBe('advance')
    expect(String(action.type)).not.toBe('open_down_payment')
  })

  it('returns advance when entrada is paid and states are synchronized', () => {
    const action = resolvePrimaryWorkflowAction(
      buildSnapshot({
        sale: {
          contract: pendingDownContract,
          summary: { down_payment_paid: true } as SaleDetail['summary'],
        },
      }),
    )
    expect(action.type).toBe('advance')
  })

  it('routes unpaid reservation to finance handoff even when payment lines are empty', () => {
    const action = resolvePrimaryWorkflowAction(
      buildSnapshot({
        sale: {
          contract: { id: 'c1', payments: [] } as Contract,
          summary: { down_payment_paid: false } as SaleDetail['summary'],
        },
      }),
    )
    expect(action.type).toBe('create_finance_handoff')
  })
})

describe('findPendingDownPayment', () => {
  it('finds pending down payment only', () => {
    expect(findPendingDownPayment(pendingDownContract)?.id).toBe('p1')
  })
})

describe('isPrimaryActionDisabled', () => {
  it('disables advance while sync is required', () => {
    expect(
      isPrimaryActionDisabled({ type: 'sync_required' }, { pending: false, blockers: [] }),
    ).toBe(true)
  })

  it('disables action when blockers exist', () => {
    expect(
      isPrimaryActionDisabled({ type: 'advance' }, { pending: false, blockers: ['Cliente não associado'] }),
    ).toBe(true)
  })
})

describe('isWorkflowSynchronized', () => {
  it('detects stale command/sale mismatch', () => {
    const snapshot = buildSnapshot({
      sale: { workflow: { current_state: 'reservation' } as SaleDetail['workflow'] },
      command: { current_state: 'entrada_recebida' },
    })
    expect(isWorkflowSynchronized(snapshot)).toBe(false)
  })
})
