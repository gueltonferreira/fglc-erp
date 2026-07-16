import { QueryClient } from '@tanstack/react-query'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import type { SaleDetail } from '@/types/sales'
import type { WorkflowAdvanceResult, WorkflowCommand } from '@/types/workflow'
import {
  __resetWorkflowOrchestratorForTests,
  advanceWorkflow,
  fetchWorkflowSnapshot,
  syncWorkflowSnapshot,
  WorkflowAdvanceBlockedError,
} from '@/services/workflow-orchestrator'

const workflowId = 'wf-reservation-1'

const reservationSale: SaleDetail = {
  workflow: {
    id: workflowId,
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
  },
  contract: {
    id: 'contract-1',
    contract_number: 'CT-001',
    sale_modality: 'installment',
    client_id: 'client-1',
    lot_id: 'lot-1',
    workflow_instance_id: workflowId,
    contract_date: '2026-01-01',
    total_amount: '100000',
    down_payment: '20000',
    installment_count: 12,
    status: 'draft',
    signed_at: null,
    payments: [
      {
        id: 'payment-down',
        payment_number: 'P-001',
        installment_number: null,
        due_date: '2026-01-01',
        amount_due: '20000',
        amount_paid: '0',
        status: 'pending',
        paid_at: null,
        payment_method: null,
        bank_reference: null,
      },
    ],
  },
  summary: {
    total_amount: '100000',
    total_paid: '0',
    total_due: '20000',
    balance: '100000',
    is_fully_paid: false,
    down_payment_paid: false,
    payments_count: 1,
    paid_count: 0,
  },
}

const reservationCommand: WorkflowCommand = {
  workflow_id: workflowId,
  current_state: 'reservation',
  current_state_label: 'Reserva',
  action_label: 'Receber Entrada',
  can_advance: true,
  requires_payload: 'contract_payment',
  blockers: [],
  next_state: 'entrada_recebida',
  required_permission: 'workflow.sales.transition.financial',
}

const paidReservationSale: SaleDetail = {
  ...reservationSale,
  summary: {
    ...reservationSale.summary!,
    down_payment_paid: true,
    total_paid: '20000',
    paid_count: 1,
  },
  contract: {
    ...reservationSale.contract!,
    payments: [
      {
        ...reservationSale.contract!.payments[0],
        status: 'paid',
        amount_paid: '20000',
        paid_at: '2026-01-02T00:00:00Z',
      },
    ],
  },
}

vi.mock('@/services/sales', () => ({
  salesService: {
    get: vi.fn(),
  },
}))

vi.mock('@/services/workflow', () => ({
  workflowService: {
    getCommand: vi.fn(),
    advance: vi.fn(),
  },
}))

import { salesService } from '@/services/sales'
import { workflowService } from '@/services/workflow'

describe('workflow-orchestrator', () => {
  let queryClient: QueryClient

  beforeEach(() => {
    queryClient = new QueryClient({
      defaultOptions: { queries: { retry: false } },
    })
    __resetWorkflowOrchestratorForTests()
    vi.clearAllMocks()
  })

  afterEach(() => {
    __resetWorkflowOrchestratorForTests()
  })

  it('fetches synchronized snapshot from command and sale endpoints', async () => {
    vi.mocked(salesService.get).mockResolvedValue(reservationSale)
    vi.mocked(workflowService.getCommand).mockResolvedValue(reservationCommand)

    const snapshot = await fetchWorkflowSnapshot(queryClient, workflowId)
    expect(snapshot.sale.workflow.current_state).toBe('reservation')
    expect(snapshot.command.current_state).toBe('reservation')
  })

  it('blocks advance when refetch still reports unpaid entrada (stale summary)', async () => {
    vi.mocked(salesService.get).mockResolvedValue(reservationSale)
    vi.mocked(workflowService.getCommand).mockResolvedValue({
      ...reservationCommand,
      can_advance: true,
    })

    await expect(advanceWorkflow(queryClient, workflowId, {})).rejects.toMatchObject({
      decision: { reason: 'reservation_down_payment_unpaid' },
    })
    expect(workflowService.advance).not.toHaveBeenCalled()
  })

  it('allows advance after refetch confirms down_payment_paid=true', async () => {
    vi.mocked(salesService.get).mockResolvedValue(paidReservationSale)
    vi.mocked(workflowService.getCommand).mockResolvedValue(reservationCommand)
    vi.mocked(workflowService.advance).mockResolvedValue({
      advanced: true,
      message: 'Negócio avançado',
      operations: [],
      workflow: {
        ...paidReservationSale.workflow,
        current_state: 'entrada_recebida',
        current_state_label: 'Entrada',
      },
    } as WorkflowAdvanceResult)

    const result = await advanceWorkflow(queryClient, workflowId, {})
    expect(result.advanced).toBe(true)
    expect(workflowService.advance).toHaveBeenCalledWith(workflowId, {
      expected_state: 'reservation',
    })
  })

  it('rejects Sales payment payload — Finance Task handoff is required', async () => {
    vi.mocked(salesService.get).mockResolvedValue(reservationSale)
    vi.mocked(workflowService.getCommand).mockResolvedValue(reservationCommand)

    await expect(
      advanceWorkflow(queryClient, workflowId, {
        payment: { amount_paid: 20000, payment_method: 'numerario' },
      }),
    ).rejects.toMatchObject({
      decision: { reason: 'reservation_down_payment_unpaid' },
    })
    expect(workflowService.advance).not.toHaveBeenCalled()
  })

  it('refetches sale and command after successful advance', async () => {
    vi.mocked(salesService.get)
      .mockResolvedValueOnce(paidReservationSale)
      .mockResolvedValueOnce({
        ...paidReservationSale,
        workflow: {
          ...paidReservationSale.workflow,
          current_state: 'entrada_recebida',
          current_state_label: 'Entrada',
        },
      })
    vi.mocked(workflowService.getCommand)
      .mockResolvedValueOnce(reservationCommand)
      .mockResolvedValueOnce({
        ...reservationCommand,
        current_state: 'entrada_recebida',
        action_label: 'Formalizar Contrato',
      })
    vi.mocked(workflowService.advance).mockResolvedValue({
      advanced: true,
      message: 'OK',
      operations: [],
      workflow: {
        ...paidReservationSale.workflow,
        current_state: 'entrada_recebida',
      },
    } as WorkflowAdvanceResult)

    await advanceWorkflow(queryClient, workflowId, {})
    expect(salesService.get).toHaveBeenCalledTimes(2)
    expect(workflowService.getCommand).toHaveBeenCalledTimes(2)
  })

  it('blocks concurrent advance attempts (race condition)', async () => {
    let releaseAdvance!: () => void
    const advanceGate = new Promise<void>((resolve) => {
      releaseAdvance = resolve
    })

    vi.mocked(salesService.get).mockResolvedValue(paidReservationSale)
    vi.mocked(workflowService.getCommand).mockResolvedValue(reservationCommand)
    vi.mocked(workflowService.advance).mockImplementation(async () => {
      await advanceGate
      return {
        advanced: true,
        message: 'OK',
        operations: [],
        workflow: paidReservationSale.workflow,
      } as WorkflowAdvanceResult
    })

    const first = advanceWorkflow(queryClient, workflowId, {})
    await Promise.resolve()
    const second = advanceWorkflow(queryClient, workflowId, {})

    releaseAdvance()
    await expect(first).resolves.toBeDefined()
    await expect(second).rejects.toMatchObject({
      decision: { reason: 'advance_in_progress' },
    })
  })

  it('syncWorkflowSnapshot invalidates and refetches both queries', async () => {
    vi.mocked(salesService.get).mockResolvedValue(reservationSale)
    vi.mocked(workflowService.getCommand).mockResolvedValue(reservationCommand)

    await syncWorkflowSnapshot(queryClient, workflowId)
    expect(salesService.get).toHaveBeenCalledTimes(1)
    expect(workflowService.getCommand).toHaveBeenCalledTimes(1)
  })
})

describe('workflow-orchestrator integration path', () => {
  let queryClient: QueryClient

  beforeEach(() => {
    queryClient = new QueryClient({ defaultOptions: { queries: { retry: false } } })
    __resetWorkflowOrchestratorForTests()
    vi.clearAllMocks()
  })

  it('blocks Sales entrada registration — only Cashier Finance Task advances reservation', async () => {
    vi.mocked(salesService.get).mockResolvedValue(reservationSale)
    vi.mocked(workflowService.getCommand).mockResolvedValue(reservationCommand)

    await expect(advanceWorkflow(queryClient, workflowId, {})).rejects.toBeInstanceOf(
      WorkflowAdvanceBlockedError,
    )
    await expect(
      advanceWorkflow(queryClient, workflowId, {
        payment: { amount_paid: 20000, payment_method: 'numerario' },
      }),
    ).rejects.toMatchObject({
      decision: { reason: 'reservation_down_payment_unpaid' },
    })
    expect(workflowService.advance).not.toHaveBeenCalled()

    // After Caixa confirms via Finance Task, Sales can advance without payment payload.
    vi.mocked(salesService.get).mockResolvedValue(paidReservationSale)
    vi.mocked(workflowService.getCommand).mockResolvedValue({
      ...reservationCommand,
      requires_payload: null,
      can_advance: true,
    })
    vi.mocked(workflowService.advance).mockResolvedValue({
      advanced: true,
      message: 'Negócio avançado',
      operations: [],
      workflow: {
        ...paidReservationSale.workflow,
        current_state: 'entrada_recebida',
      },
    } as WorkflowAdvanceResult)

    const result = await advanceWorkflow(queryClient, workflowId, {})
    expect(result.advanced).toBe(true)
    expect(workflowService.advance).toHaveBeenCalledWith(workflowId, {
      expected_state: 'reservation',
    })
  })
})
