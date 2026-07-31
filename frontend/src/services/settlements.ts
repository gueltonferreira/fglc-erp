import { api, getAccessToken } from '@/services/api'
import type { PaginatedResponse } from '@/types/common'

export interface Settlement {
  id: string
  development_id: string
  development_name: string
  lot_id: string
  lot_code: string
  client_id: string | null
  client_name: string | null
  contract_id: string | null
  contract_number: string | null
  workflow_instance_id: string
  workflow_reference: string | null
  commercial_agent_id: string | null
  commercial_agent_name: string | null
  sale_value: string
  amount_due: string
  amount_paid: string
  remaining_balance: string
  due_date: string | null
  status: string
  status_label: string
  is_overdue: boolean
  created_at: string
  updated_at: string
}

export interface SettlementPayment {
  id: string
  payment_date: string
  amount: string
  payment_method: string
  payment_method_label: string
  bank: string | null
  reference: string | null
  notes: string | null
  registered_by_id: string | null
  registered_by_name: string | null
  created_at: string
  attachments: SettlementAttachment[]
}

export interface SettlementAttachment {
  id: string
  file_name: string
  mime_type: string | null
  file_size: number
  uploaded_by_id: string | null
  created_at: string
}

export interface SettlementReconciliation {
  total_received_from_customers: string
  total_owed_to_development_owners: string
  total_already_paid: string
  outstanding_balance: string
  obligations_count: number
  paid_count: number
  pending_count: number
  partial_count: number
  overdue_count: number
}

export interface SettlementAlert {
  settlement_id: string
  lot_code: string
  client_name: string | null
  contract_number: string | null
  development_name: string
  remaining_balance: string
  due_date: string | null
  days_overdue: number | null
  status: string
  workflow_instance_id: string
  workflow_reference: string | null
}

export interface DevelopmentSettlementSummary {
  development_id: string
  development_name: string
  obligations_count: number
  total_due: string
  total_paid: string
  outstanding: string
  overdue_count: number
}

export const settlementService = {
  list: (params?: {
    skip?: number
    limit?: number
    development_id?: string
    status?: string
    overdue_only?: boolean
    search?: string
  }) =>
    api.get<PaginatedResponse<Settlement>>('/settlements', { params }).then((r) => r.data),

  get: (id: string) => api.get<Settlement>(`/settlements/${id}`).then((r) => r.data),

  getByWorkflow: (workflowId: string) =>
    api.get<Settlement | null>(`/settlements/by-workflow/${workflowId}`).then((r) => r.data),

  getReconciliation: () =>
    api.get<SettlementReconciliation>('/settlements/reconciliation').then((r) => r.data),

  getAlerts: (limit = 50) =>
    api.get<SettlementAlert[]>('/settlements/alerts', { params: { limit } }).then((r) => r.data),

  getDevelopmentSummary: (developmentId: string) =>
    api
      .get<DevelopmentSettlementSummary>(`/settlements/development/${developmentId}/summary`)
      .then((r) => r.data),

  listPayments: (id: string) =>
    api.get<SettlementPayment[]>(`/settlements/${id}/payments`).then((r) => r.data),

  registerPayment: (
    id: string,
    data: {
      payment_date: string
      amount: number
      payment_method: string
      bank?: string
      reference?: string
      notes?: string
    },
  ) => api.post<SettlementPayment>(`/settlements/${id}/payments`, data).then((r) => r.data),

  uploadAttachment: async (paymentId: string, file: File) => {
    const form = new FormData()
    form.append('file', file)
    const token = getAccessToken()
    const response = await fetch(
      `${import.meta.env.VITE_API_BASE_URL ?? '/api/v1'}/settlements/payments/${paymentId}/attachments`,
      {
        method: 'POST',
        headers: token ? { Authorization: `Bearer ${token}` } : {},
        body: form,
      },
    )
    if (!response.ok) throw new Error('Upload failed')
    return response.json() as Promise<SettlementAttachment>
  },

  attachmentDownloadUrl: (attachmentId: string) =>
    `${import.meta.env.VITE_API_BASE_URL ?? '/api/v1'}/settlements/attachments/${attachmentId}/download`,
}
