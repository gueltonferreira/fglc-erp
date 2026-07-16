import { api } from '@/services/api'
import type { PlanItem, Receivable } from '@/types/sales'

export interface FinanceDashboard {
  total_contracted: string
  total_received: string
  total_outstanding: string
  total_penalties: string
  overdue_installments_count: number
  active_contracts_count: number
  by_modality: Array<{ modality: string; count: number; total_amount: string }>
}

export const financeService = {
  getDashboard: () =>
    api.get<FinanceDashboard>('/finance/dashboard').then((r) => r.data),

  listReceivables: (contractId: string) =>
    api.get<Receivable[]>(`/finance/contracts/${contractId}/receivables`).then((r) => r.data),

  applyPlan: (
    contractId: string,
    data: { items: PlanItem[]; replace_future_only?: boolean },
  ) => api.put(`/finance/contracts/${contractId}/plan`, data).then((r) => r.data),

  suggestPlan: (
    contractId: string,
    data: { frequency: string; installment_count: number; start_date?: string },
  ) => api.post<PlanItem[]>(`/finance/contracts/${contractId}/plan/suggest`, data).then((r) => r.data),

  renegotiate: (
    contractId: string,
    data: { items: PlanItem[]; reason?: string },
  ) => api.post(`/finance/contracts/${contractId}/renegotiate`, data).then((r) => r.data),

  planSummary: (contractId: string) =>
    api.get(`/finance/contracts/${contractId}/plan-summary`).then((r) => r.data),
}
