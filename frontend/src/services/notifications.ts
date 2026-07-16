import { api } from '@/services/api'
import type { PaginatedResponse } from '@/types/common'

export interface AppNotification {
  id: string
  title: string
  body: string
  channel: string
  entity_type: string | null
  entity_id: string | null
  is_read: boolean
  read_at: string | null
  created_at: string
  metadata: Record<string, unknown> | null
}

export const notificationsService = {
  list: (params?: {
    skip?: number
    limit?: number
    unread_only?: boolean
    entity_id?: string
  }) =>
    api
      .get<PaginatedResponse<AppNotification>>('/notifications', { params })
      .then((r) => r.data),

  markRead: (id: string) =>
    api.post<AppNotification>(`/notifications/${id}/read`).then((r) => r.data),
}
