import { api } from '@/services/api'
import type { PaginatedResponse } from '@/types/common'
import type {
  AgendaEvent,
  CommercialContact,
  FollowUp,
  Lead,
  LeadInput,
  Pipeline,
  Reminder,
} from '@/types/crm'

export const leadService = {
  list: (params?: {
    skip?: number
    limit?: number
    search?: string
    status?: string
    owner_id?: string
  }) => api.get<PaginatedResponse<Lead>>('/crm/leads', { params }).then((r) => r.data),

  getPipeline: (params?: { owner_id?: string }) =>
    api.get<Pipeline>('/crm/leads/pipeline', { params }).then((r) => r.data),

  get: (id: string) => api.get<Lead>(`/crm/leads/${id}`).then((r) => r.data),

  create: (data: LeadInput) => api.post<Lead>('/crm/leads', data).then((r) => r.data),

  update: (id: string, data: Partial<LeadInput & { lost_reason?: string }>) =>
    api.patch<Lead>(`/crm/leads/${id}`, data).then((r) => r.data),

  updateStatus: (id: string, status: string, lost_reason?: string) =>
    api.patch<Lead>(`/crm/leads/${id}/status`, { status, lost_reason }).then((r) => r.data),

  convert: (id: string) =>
    api.post<{ lead: Lead; client_id: string; client_number: string; message: string }>(
      `/crm/leads/${id}/convert`
    ).then((r) => r.data),

  remove: (id: string) => api.delete(`/crm/leads/${id}`).then((r) => r.data),
}

export const contactService = {
  listByLead: (leadId: string) =>
    api.get<CommercialContact[]>(`/crm/contacts/lead/${leadId}`).then((r) => r.data),

  create: (data: {
    lead_id: string
    contact_type: string
    subject: string
    notes?: string
    contacted_at: string
  }) => api.post<CommercialContact>('/crm/contacts', data).then((r) => r.data),
}

export const followUpService = {
  list: (params?: { skip?: number; limit?: number; lead_id?: string; status?: string }) =>
    api.get<PaginatedResponse<FollowUp>>('/crm/follow-ups', { params }).then((r) => r.data),

  create: (data: {
    lead_id: string
    title: string
    description?: string
    due_at: string
    assigned_to_id?: string
  }) => api.post<FollowUp>('/crm/follow-ups', data).then((r) => r.data),

  update: (id: string, data: Partial<{ title: string; description: string; due_at: string; status: string }>) =>
    api.patch<FollowUp>(`/crm/follow-ups/${id}`, data).then((r) => r.data),
}

export const agendaService = {
  list: (params?: { skip?: number; limit?: number; lead_id?: string; status?: string }) =>
    api.get<PaginatedResponse<AgendaEvent>>('/crm/agenda', { params }).then((r) => r.data),

  create: (data: {
    title: string
    description?: string
    event_type: string
    scheduled_at: string
    duration_minutes?: number
    location?: string
    lead_id?: string
    assigned_to_id?: string
  }) => api.post<AgendaEvent>('/crm/agenda', data).then((r) => r.data),

  update: (id: string, data: Partial<{ title: string; status: string; scheduled_at: string }>) =>
    api.patch<AgendaEvent>(`/crm/agenda/${id}`, data).then((r) => r.data),
}

export const reminderService = {
  list: (params?: { skip?: number; limit?: number; pending_only?: boolean }) =>
    api.get<PaginatedResponse<Reminder>>('/crm/reminders', { params }).then((r) => r.data),

  create: (data: {
    title: string
    message?: string
    remind_at: string
    lead_id?: string
    user_id: string
  }) => api.post<Reminder>('/crm/reminders', data).then((r) => r.data),

  acknowledge: (id: string) =>
    api.post<Reminder>(`/crm/reminders/${id}/acknowledge`).then((r) => r.data),
}
