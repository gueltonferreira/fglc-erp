import type { ReactNode } from 'react'
import { render, screen } from '@testing-library/react'
import { describe, expect, it, vi } from 'vitest'

import { SaleDocumentationPanel } from '@/components/workflow/SaleDocumentationPanel'

vi.mock('@/services/documentation', () => ({
  documentationService: {
    listForWorkflow: vi.fn(),
    downloadAttachment: vi.fn(),
  },
  postSaleService: {
    requestDuat: vi.fn(),
  },
}))

vi.mock('@/components/auth/Can', () => ({
  Can: ({ children }: { children: ReactNode }) => <>{children}</>,
}))

vi.mock('@/components/providers/ConfirmProvider', () => ({
  useConfirm: () => vi.fn().mockResolvedValue(true),
}))

vi.mock('@tanstack/react-query', () => ({
  useQueryClient: () => ({ invalidateQueries: vi.fn() }),
  useQuery: () => ({
    isLoading: false,
    data: [
      {
        id: 'doc-1',
        document_type_label: 'Contrato',
        status_label: 'Emitido',
        reference_number: 'DOC-001',
        issued_at: '2026-07-10T10:00:00Z',
        notes: 'Observação',
        attachments: [{ id: 'att-1', file_name: 'contrato.pdf' }],
      },
    ],
  }),
  useMutation: () => ({
    isPending: false,
    mutate: vi.fn(),
  }),
}))

describe('SaleDocumentationPanel', () => {
  it('renders mapped documentation items with primitive fields only', () => {
    render(<SaleDocumentationPanel workflowId="wf-1" />)

    expect(screen.getByText('Contrato')).toBeInTheDocument()
    expect(screen.getByText(/Emitido/)).toBeInTheDocument()
    expect(screen.getByText(/DOC-001/)).toBeInTheDocument()
    expect(screen.getByText('Observação')).toBeInTheDocument()
    expect(screen.getByText('contrato.pdf')).toBeInTheDocument()
  })
})
