export type LeadStatus =
  | 'new'
  | 'contacted'
  | 'visit_scheduled'
  | 'negotiation'
  | 'reservation'
  | 'converted'
  | 'lost'

export const LEAD_STATUS_LABELS: Record<LeadStatus, string> = {
  new: 'Novo',
  contacted: 'Contactado',
  visit_scheduled: 'Visita Agendada',
  negotiation: 'Negociação',
  reservation: 'Reserva',
  converted: 'Convertido',
  lost: 'Perdido',
}

export const LEAD_PIPELINE_ORDER: LeadStatus[] = [
  'new',
  'contacted',
  'visit_scheduled',
  'negotiation',
  'reservation',
  'converted',
  'lost',
]

export const LEAD_ORIGIN_LABELS: Record<string, string> = {
  website: 'Website',
  referral: 'Referência',
  walk_in: 'Presencial',
  social_media: 'Redes Sociais',
  phone: 'Telefone',
  event: 'Evento',
  other: 'Outro',
}

export const CONTACT_TYPE_LABELS: Record<string, string> = {
  call: 'Telefone',
  email: 'E-mail',
  visit: 'Visita',
  whatsapp: 'WhatsApp',
  meeting: 'Reunião',
  other: 'Outro',
}

export const AGENDA_EVENT_TYPE_LABELS: Record<string, string> = {
  visit: 'Visita',
  call: 'Chamada',
  meeting: 'Reunião',
  presentation: 'Apresentação',
}

export interface Lead {
  id: string
  lead_number: string
  full_name: string
  email: string | null
  phone: string | null
  origin: string
  interest: string | null
  budget: string | null
  status: LeadStatus
  development_id: string | null
  owner_id: string | null
  client_id: string | null
  notes: string | null
  lost_reason: string | null
  converted_at: string | null
  created_at: string
  updated_at: string
  development_name: string | null
  owner_name: string | null
  client_number: string | null
}

export interface LeadInput {
  full_name: string
  email?: string
  phone?: string
  origin: string
  interest?: string
  budget?: number
  status?: LeadStatus
  development_id?: string | null
  owner_id?: string | null
  notes?: string
}

export interface PipelineColumn {
  status: string
  label: string
  leads: Lead[]
}

export interface Pipeline {
  columns: PipelineColumn[]
  total: number
}

export interface CommercialContact {
  id: string
  lead_id: string
  contact_type: string
  subject: string
  notes: string | null
  contacted_at: string
  created_by_id: string | null
  created_by_name: string | null
  created_at: string
}

export interface FollowUp {
  id: string
  lead_id: string
  title: string
  description: string | null
  due_at: string
  status: string
  completed_at: string | null
  assigned_to_id: string | null
  created_by_id: string | null
  assigned_to_name: string | null
  lead_name: string | null
  created_at: string
}

export interface AgendaEvent {
  id: string
  lead_id: string | null
  title: string
  description: string | null
  event_type: string
  scheduled_at: string
  duration_minutes: number
  location: string | null
  status: string
  assigned_to_id: string | null
  created_by_id: string | null
  assigned_to_name: string | null
  lead_name: string | null
  created_at: string
}

export interface Reminder {
  id: string
  lead_id: string | null
  follow_up_id: string | null
  agenda_event_id: string | null
  title: string
  message: string | null
  remind_at: string
  user_id: string
  acknowledged_at: string | null
  is_active: boolean
  created_by_id: string | null
  lead_name: string | null
  created_at: string
}
