import { api } from '@/services/api'
import type { PaginatedResponse } from '@/types/common'

export interface ObligationBalance {
  sold_lots_count: number
  amount_per_lot: string
  total_due: string
  total_paid: string
  outstanding: string
}

export interface DevelopmentObligation {
  id: string
  name: string
  development_id: string
  development_name: string
  description: string | null
  status: string
  status_label: string
  calculation_rule_type: string
  calculation_rule_label: string
  rule_config: Record<string, unknown>
  created_by_id: string | null
  updated_by_id: string | null
  created_at: string
  updated_at: string
  balance: ObligationBalance
}

export interface ObligationSummary {
  obligation_id: string
  name: string
  development_id: string
  development_name: string
  status: string
  total_due: string
  total_paid: string
  outstanding: string
  sold_lots_count: number
  amount_per_lot: string
}

export interface DevelopmentObligationDashboard {
  development_id: string
  development_name: string
  obligations: ObligationSummary[]
}

export interface ObligationAttachment {
  id: string
  file_name: string
  mime_type: string | null
  file_size: number
  uploaded_by_id: string | null
  created_at: string
}

export interface ObligationPayment {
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
  attachments: ObligationAttachment[]
}

export interface ObligationCreateInput {
  name: string
  development_id: string
  description?: string | null
  status?: string
  calculation_rule_type?: string
  rule_config: { amount_per_lot: number | string }
}

export interface ObligationUpdateInput {
  name?: string
  description?: string | null
  status?: string
  calculation_rule_type?: string
  rule_config?: { amount_per_lot: number | string }
}

export interface ObligationPaymentInput {
  payment_date: string
  amount: number
  payment_method: string
  bank?: string | null
  reference?: string | null
  notes?: string | null
}

export const developmentObligationService = {
  list: (params?: { skip?: number; limit?: number; development_id?: string; status?: string }) =>
    api
      .get<PaginatedResponse<DevelopmentObligation>>('/development-obligations', { params })
      .then((r) => r.data),

  get: (id: string) =>
    api.get<DevelopmentObligation>(`/development-obligations/${id}`).then((r) => r.data),

  create: (data: ObligationCreateInput) =>
    api.post<DevelopmentObligation>('/development-obligations', data).then((r) => r.data),

  update: (id: string, data: ObligationUpdateInput) =>
    api.patch<DevelopmentObligation>(`/development-obligations/${id}`, data).then((r) => r.data),

  remove: (id: string) => api.delete(`/development-obligations/${id}`).then((r) => r.data),

  getDevelopmentDashboard: (developmentId: string) =>
    api
      .get<DevelopmentObligationDashboard>(`/development-obligations/dashboard/${developmentId}`)
      .then((r) => r.data),

  listPayments: (obligationId: string) =>
    api
      .get<ObligationPayment[]>(`/development-obligations/${obligationId}/payments`)
      .then((r) => r.data),

  registerPayment: (obligationId: string, data: ObligationPaymentInput) =>
    api
      .post<ObligationPayment>(`/development-obligations/${obligationId}/payments`, data)
      .then((r) => r.data),

  uploadAttachment: (paymentId: string, file: File) => {
    const form = new FormData()
    form.append('file', file)
    return api
      .post<ObligationAttachment>(`/development-obligations/payments/${paymentId}/attachments`, form, {
        headers: { 'Content-Type': 'multipart/form-data' },
      })
      .then((r) => r.data)
  },

  attachmentDownloadUrl: (attachmentId: string) =>
    `${api.defaults.baseURL}/development-obligations/attachments/${attachmentId}/download`,
}
