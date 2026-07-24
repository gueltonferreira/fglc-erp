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

  changePrice: (
    id: string,
    data: {
      total_amount: number
      down_payment?: number
      reason: string
      confirm_significant_deviation?: boolean
    },
  ) => api.post<ContractDetail>(`/contracts/${id}/change-price`, data).then((r) => r.data),

  sign: (id: string) => api.post<ContractDetail>(`/contracts/${id}/sign`).then((r) => r.data),

  activate: (id: string) =>
    api.post<ContractDetail>(`/contracts/${id}/activate`).then((r) => r.data),

  complete: (id: string) =>
    api.post<ContractDetail>(`/contracts/${id}/complete`).then((r) => r.data),

  cancel: (id: string) => api.post<ContractDetail>(`/contracts/${id}/cancel`).then((r) => r.data),

  downloadPdf: async (id: string, fileName: string) => {
    const response = await api.get(`/contracts/${id}/download`, { responseType: 'blob' })
    const url = window.URL.createObjectURL(response.data)
    const link = document.createElement('a')
    link.href = url
    link.download = fileName
    document.body.appendChild(link)
    link.click()
    link.remove()
    window.URL.revokeObjectURL(url)
  },
}
