import { api } from '@/services/api'
import type {
  AllowedTransitionsResponse,
  WorkflowInstance,
} from '@/types/workflow'

export const workflowService = {
  getByLead: (leadId: string) =>
    api.get<WorkflowInstance>(`/workflow/sales/by-lead/${leadId}`).then((r) => r.data),

  start: (data: { lead_id: string; lot_id?: string }) =>
    api.post<WorkflowInstance>('/workflow/sales', data).then((r) => r.data),

  get: (id: string) => api.get<WorkflowInstance>(`/workflow/sales/${id}`).then((r) => r.data),

  getAllowedTransitions: (id: string) =>
    api.get<AllowedTransitionsResponse>(`/workflow/sales/${id}/transitions/allowed`).then((r) => r.data),

  transition: (id: string, data: { to_state: string; observations?: string; document_ids?: string[] }) =>
    api.post<WorkflowInstance>(`/workflow/sales/${id}/transition`, data).then((r) => r.data),

  link: (id: string, data: { client_id?: string; lot_id?: string; development_id?: string }) =>
    api.patch<WorkflowInstance>(`/workflow/sales/${id}/link`, data).then((r) => r.data),
}
