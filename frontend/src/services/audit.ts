import { api } from '@/services/api'
import type { PaginatedResponse } from '@/types/common'

export interface AuditLog {
  id: string
  user_id: string | null
  user_name: string | null
  action: string
  entity_name: string
  entity_id: string | null
  old_values: Record<string, unknown> | null
  new_values: Record<string, unknown> | null
  created_at: string
}

export const auditService = {
  list: (params?: {
    skip?: number
    limit?: number
    entity_name?: string
    entity_id?: string
    action?: string
  }) => api.get<PaginatedResponse<AuditLog>>('/audit', { params }).then((r) => r.data),
}
