import { api } from '@/services/api'
import type { PaginatedResponse } from '@/types/common'
import type { WorkflowAdvanceResult } from '@/types/workflow'

export interface FinanceTask {
  id: string
  task_code: string
  task_type: string
  status: string
  responsible_department: string
  workflow_instance_id: string
  contract_id: string | null
  client_id: string
  lot_id: string
  salesperson_id: string
  salesperson_name: string | null
  client_name: string | null
  lot_number: string | null
  workflow_reference: string | null
  expected_amount: string
  payment_modality: string
  notes: string | null
  payment_id: string | null
  receipt_id: string | null
  completed_by_id: string | null
  completed_at: string | null
  created_at: string
  updated_at: string
}

export interface FinanceTaskConfirmResult {
  task: FinanceTask
  advance: WorkflowAdvanceResult
}

export const financeTasksService = {
  list: (params?: { skip?: number; limit?: number; status?: string; q?: string }) =>
    api
      .get<PaginatedResponse<FinanceTask>>('/finance-tasks', { params })
      .then((r) => r.data),

  get: (id: string) => api.get<FinanceTask>(`/finance-tasks/${id}`).then((r) => r.data),

  getByCode: (code: string) =>
    api.get<FinanceTask>(`/finance-tasks/by-code/${encodeURIComponent(code)}`).then((r) => r.data),

  confirm: (
    id: string,
    data: {
      payment: {
        amount_paid: number
        payment_method?: string
        bank_reference?: string
        notes?: string
      }
      notes?: string
    },
  ) =>
    api
      .post<FinanceTaskConfirmResult>(`/finance-tasks/${id}/confirm`, data)
      .then((r) => r.data),

  createHandoff: (
    workflowId: string,
    data: {
      expected_state: string
      contract?: {
        sale_modality: 'cash' | 'installment'
        total_amount?: number
        down_payment: number
        installment_count: number
        notes?: string
        confirm_significant_deviation?: boolean
      }
      notes?: string
    },
  ) =>
    api
      .post<FinanceTask>(`/workflow/sales/${workflowId}/entrada-handoff`, data)
      .then((r) => r.data),
}
