import { api } from '@/services/api'
import type { PaginatedResponse } from '@/types/common'
import type { Reservation, ReservationInput } from '@/types/reservation'

export const reservationService = {
  list: (params?: {
    skip?: number
    limit?: number
    status?: string
    client_id?: string
    lot_id?: string
  }) =>
    api.get<PaginatedResponse<Reservation>>('/reservations', { params }).then((r) => r.data),
  get: (id: string) => api.get<Reservation>(`/reservations/${id}`).then((r) => r.data),
  create: (data: ReservationInput) =>
    api.post<Reservation>('/reservations', data).then((r) => r.data),
  cancel: (id: string) => api.post<Reservation>(`/reservations/${id}/cancel`).then((r) => r.data),
}
