import { render, screen } from '@testing-library/react'
import { describe, expect, it, vi } from 'vitest'

import { DocumentLibraryPage } from '@/pages/documents/DocumentLibraryPage'

vi.mock('@tanstack/react-query', () => ({
  useQuery: () => ({
    isLoading: false,
    data: {
      items: [
        {
          id: 'doc-1',
          document_type_label: 'Contrato',
          status_label: 'Emitido',
          reference_number: 'REF-001',
          workflow_instance_id: 'wf-12345678-abcd',
          created_at: '2026-07-10T10:00:00Z',
          attachments: [{ id: 'att-1' }],
        },
      ],
      total: 1,
    },
  }),
}))

describe('DocumentLibraryPage', () => {
  it('renders library table with document metadata', () => {
    render(<DocumentLibraryPage />)

    expect(screen.getByText('Biblioteca Documental')).toBeInTheDocument()
    expect(screen.getByText('Contrato')).toBeInTheDocument()
    expect(screen.getByText('REF-001')).toBeInTheDocument()
    expect(screen.getByText('Emitido')).toBeInTheDocument()
    expect(screen.getByText('1')).toBeInTheDocument()
  })
})
