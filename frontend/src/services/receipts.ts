import { api } from '@/services/api'
import type { PaginatedResponse } from '@/types/common'
import type { Receipt } from '@/types/receipt'

export const receiptService = {
  list: (params?: { skip?: number; limit?: number; search?: string }) =>
    api.get<PaginatedResponse<Receipt>>('/receipts', { params }).then((r) => r.data),
  get: (id: string) => api.get<Receipt>(`/receipts/${id}`).then((r) => r.data),
}
