import { api } from '@/services/api'
import type {
  AllowedTransitionsResponse,
  WorkflowAvailableLotsResponse,
  WorkflowInstance,
} from '@/types/workflow'

export const workflowService = {
  getByLead: (leadId: string) =>
    api.get<WorkflowInstance>(`/workflow/sales/by-lead/${leadId}`).then((r) => r.data),

  start: (data: { lead_id: string; lot_id?: string }) =>
    api.post<WorkflowInstance>('/workflow/sales', data).then((r) => r.data),

  reserveFromLot: (data: {
    lot_id: string
    client_id?: string
    full_name?: string
    email?: string
    phone?: string
    notes?: string
  }) => api.post<WorkflowInstance>('/workflow/sales/reserve-from-lot', data).then((r) => r.data),

  get: (id: string) => api.get<WorkflowInstance>(`/workflow/sales/${id}`).then((r) => r.data),

  getAllowedTransitions: (id: string) =>
    api.get<AllowedTransitionsResponse>(`/workflow/sales/${id}/transitions/allowed`).then((r) => r.data),

  getAvailableLots: (id: string) =>
    api.get<WorkflowAvailableLotsResponse>(`/workflow/sales/${id}/available-lots`).then((r) => r.data),

  searchAvailableLots: (id: string, q: string, limit = 20) =>
    api
      .get<WorkflowAvailableLotsResponse>(`/workflow/sales/${id}/available-lots`, {
        params: { q, limit },
      })
      .then((r) => r.data),

  transition: (id: string, data: { to_state: string; observations?: string; document_ids?: string[] }) =>
    api
      .post<WorkflowInstance | WorkflowCancelPending>(`/workflow/sales/${id}/transition`, data, {
        validateStatus: (status) => (status >= 200 && status < 300) || status === 202,
      })
      .then((r) => {
        if (r.status === 202) {
          return r.data as WorkflowCancelPending
        }
        return r.data as WorkflowInstance
      }),

  link: (id: string, data: { client_id?: string; lot_id?: string; development_id?: string }) =>
    api.patch<WorkflowInstance>(`/workflow/sales/${id}/link`, data).then((r) => r.data),

  getCommand: (id: string) =>
    api.get<import('@/types/workflow').WorkflowCommand>(`/workflow/sales/${id}/command`).then((r) => r.data),

  advance: (id: string, data: import('@/types/workflow').WorkflowAdvanceRequest) =>
    api
      .post<import('@/types/workflow').WorkflowAdvanceResult>(`/workflow/sales/${id}/advance`, data)
      .then((r) => r.data),
}

export type WorkflowCancelPending = {
  approval_status: string
  request_id: string | null
  reference_number: string | null
  message?: string
}

export function isWorkflowCancelPending(
  value: WorkflowInstance | WorkflowCancelPending,
): value is WorkflowCancelPending {
  return 'approval_status' in value && !('current_state' in value)
}
