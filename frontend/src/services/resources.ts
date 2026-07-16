import { api } from '@/services/api'
import type { PaginatedResponse } from '@/types/common'
import type { DashboardStats } from '@/types/dashboard'
import type { Development, DevelopmentInput } from '@/types/development'
import type { Client, ClientInput } from '@/types/client'
import type { Lot, LotInput } from '@/types/lot'
import type { Permission, Role, RoleDetail, User } from '@/types/auth'

export const dashboardService = {
  getStats: () => api.get<DashboardStats>('/dashboard/stats').then((r) => r.data),
}

export const developmentService = {
  list: (params?: { skip?: number; limit?: number; search?: string }) =>
    api.get<PaginatedResponse<Development>>('/developments', { params }).then((r) => r.data),
  get: (id: string) => api.get<Development>(`/developments/${id}`).then((r) => r.data),
  create: (data: DevelopmentInput) =>
    api
      .post<Development | DevelopmentCreatePending>('/developments', data, {
        validateStatus: (status) => (status >= 200 && status < 300) || status === 202,
      })
      .then((r) => {
        if (r.status === 202) {
          return r.data as DevelopmentCreatePending
        }
        return r.data as Development
      }),
  update: (id: string, data: Partial<DevelopmentInput>) =>
    api.patch<Development>(`/developments/${id}`, data).then((r) => r.data),
  remove: (id: string) => api.delete(`/developments/${id}`).then((r) => r.data),
}

export type DevelopmentCreatePending = {
  approval_status: string
  request_id: string | null
  reference_number: string | null
  message?: string
}

export function isDevelopmentCreatePending(
  value: Development | DevelopmentCreatePending,
): value is DevelopmentCreatePending {
  return 'approval_status' in value && !('id' in value && 'code' in value && 'lots_count' in value)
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

function normalizeLotPayload(data: LotInput): LotInput
function normalizeLotPayload(data: Partial<LotInput>): Partial<LotInput>
function normalizeLotPayload(data: LotInput | Partial<LotInput>): LotInput | Partial<LotInput> {
  const next = { ...data }
  if ('block' in next && next.block === '') {
    next.block = undefined
  }
  return next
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
  create: (data: LotInput) =>
    api.post<Lot>('/lots', normalizeLotPayload(data)).then((r) => r.data),
  update: (id: string, data: Partial<LotInput>) =>
    api.patch<Lot>(`/lots/${id}`, normalizeLotPayload(data)).then((r) => r.data),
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
    role_id: string
    phone?: string | null
    department?: string | null
    position?: string | null
    must_change_password?: boolean
  }) => api.post<User>('/users', data).then((r) => r.data),
  update: (
    id: string,
    data: Partial<{
      full_name: string
      phone: string | null
      department: string | null
      position: string | null
      is_active: boolean
      role_id: string | null
      password: string
      must_change_password: boolean
    }>
  ) => api.patch<User>(`/users/${id}`, data).then((r) => r.data),
  resetPassword: (id: string) =>
    api.post<{ temporary_password: string; must_change_password: boolean }>(`/users/${id}/reset-password`).then((r) => r.data),
  remove: (id: string) => api.delete(`/users/${id}`).then((r) => r.data),
}

export const roleService = {
  list: () => api.get<Role[]>('/roles').then((r) => r.data),
  get: (code: string) => api.get<RoleDetail>(`/roles/${code}`).then((r) => r.data),
  create: (data: { code: string; name: string; description?: string | null }) =>
    api.post<RoleDetail>('/roles', data).then((r) => r.data),
  update: (code: string, data: Partial<{ name: string; description: string | null; is_active: boolean }>) =>
    api.patch<RoleDetail>(`/roles/${code}`, data).then((r) => r.data),
  setPermissions: (code: string, permission_codes: string[]) =>
    api.put<RoleDetail>(`/roles/${code}/permissions`, { permission_codes }).then((r) => r.data),
  remove: (code: string) => api.delete(`/roles/${code}`).then((r) => r.data),
  permissionsCatalog: () =>
    api.get<Permission[]>('/roles/permissions/catalog').then((r) => r.data),
}
