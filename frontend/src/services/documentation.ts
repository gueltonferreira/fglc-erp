import { toDocumentationListItem, toDocumentationListItems, type DocumentationListItem } from '@/lib/documentation-mapper'
import { api } from '@/services/api'

export type { DocumentationListItem }

export interface SaleDocumentationItem {
  id: string
  workflow_instance_id: string
  contract_id: string | null
  document_type: string
  document_type_label: string
  status: string
  status_label: string
  reference_number: string | null
  version: number
  issued_at: string | null
  issued_by_id: string | null
  responsible_id: string | null
  notes: string | null
  created_at: string
  updated_at: string
  attachments?: Array<{
    id: string
    file_name: string
    file_path: string
    mime_type: string | null
    file_size: number | null
  }>
}

export interface RegisterDocumentationInput {
  document_type: string
  reference_number: string
  issued_at: string
  notes?: string
  file: File
}

export const documentationService = {
  listForWorkflow: (workflowId: string) =>
    api
      .get<SaleDocumentationItem[]>(`/documentation/workflow/${workflowId}`)
      .then((r) => toDocumentationListItems(r.data)),

  listLibrary: (params?: { skip?: number; limit?: number; search?: string; document_type?: string }) =>
    api
      .get<{ items: SaleDocumentationItem[]; total: number }>('/documentation/library', { params })
      .then((r) => ({
        items: toDocumentationListItems(r.data.items),
        total: r.data.total,
      })),

  register: (workflowId: string, input: RegisterDocumentationInput) => {
    const form = new FormData()
    form.append('document_type', input.document_type)
    form.append('reference_number', input.reference_number)
    form.append('issued_at', input.issued_at)
    if (input.notes) form.append('notes', input.notes)
    form.append('file', input.file)
    return api
      .post<SaleDocumentationItem>(`/documentation/workflow/${workflowId}/register`, form)
      .then((r) => toDocumentationListItem(r.data))
  },

  downloadAttachment: async (attachmentId: string, fileName: string) => {
    const response = await api.get(`/documentation/attachments/${attachmentId}/download`, {
      responseType: 'blob',
    })
    const url = window.URL.createObjectURL(response.data)
    const link = document.createElement('a')
    link.href = url
    link.download = fileName
    document.body.appendChild(link)
    link.click()
    link.remove()
    window.URL.revokeObjectURL(url)
  },
}

export interface PostSaleServiceItem {
  id: string
  reference_number: string
  service_type: string
  service_type_label: string
  client_id: string
  lot_id: string
  workflow_instance_id: string | null
  amount: string
  status: string
  status_label: string
  handled_by_fglc: boolean
  notes: string | null
  created_at: string
}

export const postSaleService = {
  list: (params?: { skip?: number; limit?: number; status?: string; service_type?: string }) =>
    api.get<{ items: PostSaleServiceItem[]; total: number }>('/post-sale/services', { params }).then((r) => r.data),

  get: (serviceId: string) =>
    api.get<PostSaleServiceItem>(`/post-sale/services/${serviceId}`).then((r) => r.data),

  requestDuat: (data: {
    workflow_instance_id: string
    handled_by_fglc: boolean
    amount?: number
    notes?: string
  }) => api.post<PostSaleServiceItem>('/post-sale/services/duat-request', data).then((r) => r.data),

  pay: (serviceId: string, data: { amount_paid: number; payment_method?: string }) =>
    api.post<PostSaleServiceItem>(`/post-sale/services/${serviceId}/pay`, data).then((r) => r.data),

  close: (serviceId: string) =>
    api.post<PostSaleServiceItem>(`/post-sale/services/${serviceId}/close`, {}).then((r) => r.data),
}
