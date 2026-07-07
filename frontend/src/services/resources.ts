import { api } from '@/services/api'
import type { PaginatedResponse } from '@/types/common'
import type { DashboardStats } from '@/types/dashboard'
import type { Development, DevelopmentInput } from '@/types/development'
import type { Client, ClientInput } from '@/types/client'
import type { Lot, LotInput } from '@/types/lot'
import type { User } from '@/types/auth'
import type { Role } from '@/types/auth'

export const dashboardService = {
  getStats: () => api.get<DashboardStats>('/dashboard/stats').then((r) => r.data),
}

export const developmentService = {
  list: (params?: { skip?: number; limit?: number; search?: string }) =>
    api.get<PaginatedResponse<Development>>('/developments', { params }).then((r) => r.data),
  get: (id: string) => api.get<Development>(`/developments/${id}`).then((r) => r.data),
  create: (data: DevelopmentInput) => api.post<Development>('/developments', data).then((r) => r.data),
  update: (id: string, data: Partial<DevelopmentInput>) =>
    api.patch<Development>(`/developments/${id}`, data).then((r) => r.data),
  remove: (id: string) => api.delete(`/developments/${id}`).then((r) => r.data),
}

export const clientService = {
  list: (params?: { skip?: number; limit?: number; search?: string }) =>
    api.get<PaginatedResponse<Client>>('/clients', { params }).then((r) => r.data),
  get: (id: string) => api.get<Client>(`/clients/${id}`).then((r) => r.data),
  create: (data: ClientInput) => api.post<Client>('/clients', data).then((r) => r.data),
  update: (id: string, data: Partial<ClientInput>) =>
    api.patch<Client>(`/clients/${id}`, data).then((r) => r.data),
  remove: (id: string) => api.delete(`/clients/${id}`).then((r) => r.data),
}

export const lotService = {
  list: (params?: {
    skip?: number
    limit?: number
    search?: string
    development_id?: string
    status?: string
  }) => api.get<PaginatedResponse<Lot>>('/lots', { params }).then((r) => r.data),
  get: (id: string) => api.get<Lot>(`/lots/${id}`).then((r) => r.data),
  create: (data: LotInput) => api.post<Lot>('/lots', data).then((r) => r.data),
  update: (id: string, data: Partial<LotInput>) =>
    api.patch<Lot>(`/lots/${id}`, data).then((r) => r.data),
  remove: (id: string) => api.delete(`/lots/${id}`).then((r) => r.data),
}

export const userService = {
  list: (params?: { skip?: number; limit?: number; search?: string }) =>
    api.get<PaginatedResponse<User>>('/users', { params }).then((r) => r.data),
  get: (id: string) => api.get<User>(`/users/${id}`).then((r) => r.data),
  create: (data: {
    email: string
    full_name: string
    password: string
    role_id?: string | null
  }) => api.post<User>('/users', data).then((r) => r.data),
  update: (
    id: string,
    data: Partial<{
      full_name: string
      is_active: boolean
      role_id: string | null
      password: string
    }>
  ) => api.patch<User>(`/users/${id}`, data).then((r) => r.data),
  remove: (id: string) => api.delete(`/users/${id}`).then((r) => r.data),
}

export const roleService = {
  list: () => api.get<Role[]>('/roles').then((r) => r.data),
}
