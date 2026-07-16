import { api } from '@/services/api'
import type { PaginatedResponse } from '@/types/common'

export interface ApprovalOperation {
  id: string
  code: string
  name: string
  description: string | null
  module: string
  is_active: boolean
  created_at: string
  updated_at: string
}

export interface PolicyStep {
  id: string
  policy_id: string
  step_order: number
  name: string
  resolver_type: string
  resolver_value: string
  parallel_group: number | null
  required_approvals: number
  sla_minutes: number | null
}

export interface ApprovalPolicy {
  id: string
  code: string
  name: string
  description: string | null
  operation_code: string
  mode: string
  is_active: boolean
  priority: number
  conditions: Record<string, unknown> | null
  required_approvals: number
  sla_minutes: number | null
  escalation_path_id: string | null
  auto_execute: boolean
  steps: PolicyStep[]
  created_at: string
  updated_at: string
}

export interface EscalationLevel {
  id: string
  path_id: string
  level_order: number
  resolver_type: string
  resolver_value: string
  sla_minutes: number | null
}

export interface EscalationPath {
  id: string
  code: string
  name: string
  description: string | null
  is_active: boolean
  levels: EscalationLevel[]
  created_at: string
  updated_at: string
}

export interface ApprovalDelegation {
  id: string
  from_user_id: string
  to_user_id: string
  starts_at: string
  ends_at: string
  reason: string | null
  is_active: boolean
  from_user_name: string | null
  to_user_name: string | null
  created_at: string
  updated_at: string
}

export interface RequestStep {
  id: string
  request_id: string
  step_order: number
  name: string
  status: string
  resolver_type: string
  resolver_value: string
  parallel_group: number | null
  required_approvals: number
  approval_count: number
  assignee_user_id: string | null
  assignee_name: string | null
  delegated_from_id: string | null
  sla_deadline_at: string | null
  completed_at: string | null
  reassignment_count: number
}

export interface ApprovalDecision {
  id: string
  request_id: string
  step_id: string | null
  actor_id: string
  actor_name: string | null
  action: string
  comment: string | null
  created_at: string
}

export interface ApprovalExecution {
  id: string
  request_id: string
  executed_by_id: string | null
  status: string
  result_payload: Record<string, unknown> | null
  error_message: string | null
  created_at: string
}

export interface ApprovalRequest {
  id: string
  reference_number: string
  entity: string
  action: string
  operation_code: string
  request_metadata: Record<string, unknown> | null
  lock_version: number
  approval_token: string | null
  token_expires_at: string | null
  idempotency_key: string | null
  policy_id: string | null
  subject_type: string
  subject_id: string
  status: string
  mode: string
  requested_by_id: string
  requested_by_name: string | null
  payload: Record<string, unknown> | null
  context_snapshot: Record<string, unknown> | null
  current_step_order: number
  escalation_level: number
  sla_deadline_at: string | null
  decided_at: string | null
  executed_at: string | null
  rejection_reason: string | null
  notes: string | null
  amount: string | null
  steps: RequestStep[]
  decisions: ApprovalDecision[]
  execution: ApprovalExecution | null
  created_at: string
  updated_at: string
}

export interface ApprovalKpis {
  pending: number
  approved: number
  rejected: number
  executed: number
  cancelled: number
  escalated: number
  overdue: number
  inbox_count: number
  avg_decision_hours: number | null
}

export interface PolicyStepInput {
  step_order: number
  name: string
  resolver_type: string
  resolver_value: string
  parallel_group?: number | null
  required_approvals?: number
  sla_minutes?: number | null
}

export interface PolicyCreateInput {
  code: string
  name: string
  description?: string | null
  operation_code: string
  mode?: 'sequential' | 'parallel'
  is_active?: boolean
  priority?: number
  conditions?: Record<string, unknown> | null
  required_approvals?: number
  sla_minutes?: number | null
  escalation_path_id?: string | null
  auto_execute?: boolean
  steps?: PolicyStepInput[]
}

export interface PolicyUpdateInput {
  name?: string
  description?: string | null
  mode?: 'sequential' | 'parallel'
  is_active?: boolean
  priority?: number
  conditions?: Record<string, unknown> | null
  required_approvals?: number
  sla_minutes?: number | null
  escalation_path_id?: string | null
  auto_execute?: boolean
  steps?: PolicyStepInput[]
}

export interface EscalationLevelInput {
  level_order: number
  resolver_type: string
  resolver_value: string
  sla_minutes?: number | null
}

export interface EscalationPathCreateInput {
  code: string
  name: string
  description?: string | null
  is_active?: boolean
  levels?: EscalationLevelInput[]
}

export interface DelegationCreateInput {
  from_user_id: string
  to_user_id: string
  starts_at: string
  ends_at: string
  reason?: string | null
}

export const approvalsService = {
  listInbox: (params?: { skip?: number; limit?: number }) =>
    api.get<PaginatedResponse<ApprovalRequest>>('/approvals/inbox', { params }).then((r) => r.data),

  listRequests: (params?: {
    skip?: number
    limit?: number
    status?: string
    operation?: string
    search?: string
  }) => api.get<PaginatedResponse<ApprovalRequest>>('/approvals/requests', { params }).then((r) => r.data),

  getRequest: (id: string) =>
    api.get<ApprovalRequest>(`/approvals/requests/${id}`).then((r) => r.data),

  decide: (id: string, body: { action: 'approve' | 'reject'; comment?: string; expected_version?: number }) =>
    api.post<ApprovalRequest>(`/approvals/requests/${id}/decide`, body).then((r) => r.data),

  decideByToken: (body: { token: string; action: 'approve' | 'reject'; comment?: string }) =>
    api.post<ApprovalRequest>('/approvals/token/decide', body).then((r) => r.data),

  reassign: (
    id: string,
    body: { resolver_type: string; resolver_value: string },
  ) => api.post<ApprovalRequest>(`/approvals/requests/${id}/reassign`, body).then((r) => r.data),

  execute: (id: string, body?: { expected_version?: number }) =>
    api.post<ApprovalRequest>(`/approvals/requests/${id}/execute`, body ?? {}).then((r) => r.data),

  cancel: (id: string, reason?: string) =>
    api
      .post<ApprovalRequest>(`/approvals/requests/${id}/cancel`, null, { params: { reason } })
      .then((r) => r.data),

  getKpis: () => api.get<ApprovalKpis>('/approvals/kpis').then((r) => r.data),

  processSla: () =>
    api.post<{ escalated: number; message: string }>('/approvals/process-sla').then((r) => r.data),

  listOperations: () =>
    api.get<ApprovalOperation[]>('/approvals/operations').then((r) => r.data),

  createOperation: (body: {
    code: string
    name: string
    description?: string | null
    module: string
    is_active?: boolean
  }) => api.post<ApprovalOperation>('/approvals/operations', body).then((r) => r.data),

  listPolicies: () => api.get<ApprovalPolicy[]>('/approvals/policies').then((r) => r.data),

  createPolicy: (body: PolicyCreateInput) =>
    api.post<ApprovalPolicy>('/approvals/policies', body).then((r) => r.data),

  updatePolicy: (id: string, body: PolicyUpdateInput) =>
    api.patch<ApprovalPolicy>(`/approvals/policies/${id}`, body).then((r) => r.data),

  listEscalationPaths: () =>
    api.get<EscalationPath[]>('/approvals/escalation-paths').then((r) => r.data),

  createEscalationPath: (body: EscalationPathCreateInput) =>
    api.post<EscalationPath>('/approvals/escalation-paths', body).then((r) => r.data),

  listDelegations: () =>
    api.get<ApprovalDelegation[]>('/approvals/delegations').then((r) => r.data),

  createDelegation: (body: DelegationCreateInput) =>
    api.post<ApprovalDelegation>('/approvals/delegations', body).then((r) => r.data),

  deactivateDelegation: (id: string) =>
    api.delete<{ message: string }>(`/approvals/delegations/${id}`).then((r) => r.data),
}
