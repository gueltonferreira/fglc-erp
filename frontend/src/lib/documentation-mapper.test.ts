import { describe, expect, it } from 'vitest'

import { toDocumentationListItem, toDocumentationListItems } from './documentation-mapper'
import type { SaleDocumentationItem } from '@/services/documentation'

const apiItem: SaleDocumentationItem = {
  id: 'b84677b8-fe18-4aab-ac2b-b4f00daff97b',
  workflow_instance_id: '92009012-5c37-4175-ba4e-c95b814b0a0b',
  contract_id: null,
  document_type: 'contract',
  document_type_label: 'Contrato',
  status: 'issued',
  status_label: 'Emitido',
  reference_number: 'DOC-001',
  version: 1,
  issued_at: '2026-07-10T08:00:26.171073Z',
  issued_by_id: '6c65f6b3-01ff-4183-9985-1a413a51faaf',
  responsible_id: null,
  notes: 'Teste',
  created_at: '2026-07-10T08:00:26.118024Z',
  updated_at: '2026-07-10T08:00:26.171853Z',
  attachments: [
    {
      id: 'att-1',
      file_name: 'contrato.pdf',
      file_path: '/uploads/contrato.pdf',
      mime_type: 'application/pdf',
      file_size: 1024,
    },
  ],
}

describe('documentation-mapper', () => {
  it('maps API item to primitive list fields', () => {
    expect(toDocumentationListItem(apiItem)).toEqual({
      id: 'b84677b8-fe18-4aab-ac2b-b4f00daff97b',
      document_type_label: 'Contrato',
      status_label: 'Emitido',
      reference_number: 'DOC-001',
      issued_at: '2026-07-10T08:00:26.171073Z',
      notes: 'Teste',
      attachments: [{ id: 'att-1', file_name: 'contrato.pdf' }],
    })
  })

  it('ignores validation error objects in list payloads', () => {
    const payload = [
      apiItem,
      { type: 'missing', loc: ['body', 'file'], msg: 'Field required', input: null },
    ]

    expect(toDocumentationListItems(payload)).toHaveLength(1)
  })
})
