import { api } from '@/services/api'
import type { PaginatedResponse } from '@/types/common'
import type {
  ContractCreateRequest,
  ContractDetail,
  ContractListItem,
  ContractUpdatePayload,
} from '@/types/contract'

export const contractService = {
  list: (params?: {
    skip?: number
    limit?: number
    status?: string
    search?: string
  }) =>
    api
      .get<PaginatedResponse<ContractListItem>>('/contracts', { params })
      .then((r) => r.data),

  get: (id: string) => api.get<ContractDetail>(`/contracts/${id}`).then((r) => r.data),

  create: (data: ContractCreateRequest) =>
    api.post<ContractDetail>('/contracts', data).then((r) => r.data),

  update: (id: string, data: ContractUpdatePayload) =>
    api.patch<ContractDetail>(`/contracts/${id}`, data).then((r) => r.data),

  sign: (id: string) => api.post<ContractDetail>(`/contracts/${id}/sign`).then((r) => r.data),

  activate: (id: string) =>
    api.post<ContractDetail>(`/contracts/${id}/activate`).then((r) => r.data),

  complete: (id: string) =>
    api.post<ContractDetail>(`/contracts/${id}/complete`).then((r) => r.data),

  cancel: (id: string) => api.post<ContractDetail>(`/contracts/${id}/cancel`).then((r) => r.data),
}
