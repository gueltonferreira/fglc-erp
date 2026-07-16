import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it, vi, beforeEach, afterEach } from 'vitest'
import { DealWorkflowHub } from '@/components/workflow/DealWorkflowHub'
import { __resetWorkflowOrchestratorForTests } from '@/services/workflow-orchestrator'

const workflowId = 'wf-integration-1'

vi.mock('react-router-dom', () => ({
  Link: ({ children }: { children: React.ReactNode }) => <a>{children}</a>,
}))

vi.mock('@/services/resources', () => ({
  lotService: {
    get: vi.fn().mockResolvedValue({
      id: 'lot-1',
      lot_number: 'A1',
      development_id: 'dev-1',
      block: null,
      lot_type: 'residential',
      area: '300',
      price: '100000',
      status: 'reserved',
      registry_number: null,
      development_name: 'Dev',
      development_code: 'DEV',
    }),
  },
}))

vi.mock('@/services/documentation', () => ({
  documentationService: {
    listForWorkflow: vi.fn().mockResolvedValue([]),
    register: vi.fn(),
  },
  postSaleService: {
    requestDuat: vi.fn(),
  },
}))

vi.mock('@/services/finance', () => ({
  financeService: {
    listReceivables: vi.fn().mockResolvedValue([]),
  },
}))

vi.mock('@/components/auth/Can', () => ({
  Can: ({ children }: { children: React.ReactNode }) => <>{children}</>,
}))

vi.mock('@/components/workflow/LotAssociationSearch', () => ({
  LotAssociationSearch: () => null,
}))

const reservationSale = {
  workflow: {
    id: workflowId,
    reference_number: 'WF-INT-001',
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

const reservationCommand = {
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

const advanceMock = vi.fn()

vi.mock('@/services/sales', () => ({
  salesService: {
    get: vi.fn(),
  },
}))

vi.mock('@/services/workflow', () => ({
  workflowService: {
    getCommand: vi.fn(),
    advance: (...args: unknown[]) => advanceMock(...args),
    link: vi.fn(),
    searchAvailableLots: vi.fn().mockResolvedValue({ items: [], total: 0 }),
  },
}))

import { salesService } from '@/services/sales'
import { workflowService } from '@/services/workflow'

function renderHub() {
  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  })
  return {
    queryClient,
    ...render(
      <QueryClientProvider client={queryClient}>
        <DealWorkflowHub workflowId={workflowId} />
      </QueryClientProvider>,
    ),
  }
}

describe('DealWorkflowHub integration regression', () => {
  beforeEach(() => {
    __resetWorkflowOrchestratorForTests()
    vi.clearAllMocks()
    vi.mocked(salesService.get).mockResolvedValue(reservationSale as never)
    vi.mocked(workflowService.getCommand).mockResolvedValue(reservationCommand as never)
    advanceMock.mockReset()
  })

  afterEach(() => {
    __resetWorkflowOrchestratorForTests()
  })

  it('does not call advance on mount after command 200', async () => {
    renderHub()
    await waitFor(() => {
      expect(screen.getByRole('button', { name: 'Receber Entrada' })).toBeInTheDocument()
    })
    expect(advanceMock).not.toHaveBeenCalled()
  })

  it('opens payment flow instead of bare advance when entrada is unpaid', async () => {
    const user = userEvent.setup()
    renderHub()

    await waitFor(() => {
      expect(screen.getByRole('button', { name: 'Receber Entrada' })).toBeInTheDocument()
    })

    await user.click(screen.getByRole('button', { name: 'Receber Entrada' }))
    expect(advanceMock).not.toHaveBeenCalled()
    await waitFor(() => {
      expect(screen.getByRole('heading', { name: 'Registar pagamento' })).toBeInTheDocument()
    })
  })

  it('calls advance with payment payload only after user confirms entrada', async () => {
    const user = userEvent.setup()
    advanceMock.mockResolvedValue({
      advanced: true,
      message: 'Entrada registada',
      operations: ['payment_registered'],
      workflow: {
        ...reservationSale.workflow,
        current_state: 'entrada_recebida',
        current_state_label: 'Entrada',
      },
    })

    renderHub()
    await waitFor(() => expect(screen.getByRole('button', { name: 'Receber Entrada' })).toBeInTheDocument())
    await user.click(screen.getByRole('button', { name: 'Receber Entrada' }))
    await waitFor(() =>
      expect(screen.getByRole('heading', { name: 'Registar pagamento' })).toBeInTheDocument(),
    )
    await user.click(screen.getByRole('button', { name: 'Confirmar pagamento' }))

    await waitFor(() => {
      expect(advanceMock).toHaveBeenCalledTimes(1)
    })
    expect(advanceMock).toHaveBeenCalledWith(workflowId, {
      expected_state: 'reservation',
      payment: expect.objectContaining({ amount_paid: 20000 }),
    })
  })
})
