export type SaleWorkflowState =
  | 'lead'
  | 'qualified'
  | 'visit_scheduled'
  | 'reservation'
  | 'entrada_recebida'
  | 'contract_signed'
  | 'in_payment'
  | 'paid_off'
  | 'lot_delivered'
  | 'duat_issued'
  | 'completed'
  | 'cancelled'

export const SALE_WORKFLOW_STATE_LABELS: Record<SaleWorkflowState, string> = {
  lead: 'Lead',
  qualified: 'Qualificado',
  visit_scheduled: 'Visita Agendada',
  reservation: 'Reserva',
  entrada_recebida: 'Entrada Recebida',
  contract_signed: 'Contrato Assinado',
  in_payment: 'Em Pagamento',
  paid_off: 'Quitado',
  lot_delivered: 'Lote Entregue',
  duat_issued: 'DUAT Emitido',
  completed: 'Concluído',
  cancelled: 'Cancelado',
}

export interface WorkflowTransition {
  id: string
  from_state: string
  to_state: string
  user_id: string | null
  user_name: string | null
  transitioned_at: string
  observations: string | null
  location_label: string | null
  latitude: string | null
  longitude: string | null
  document_ids: string[]
  metadata_json: Record<string, unknown> | null
}

export interface WorkflowInstance {
  id: string
  reference_number: string
  workflow_type: string
  workflow_name?: string
  current_state: SaleWorkflowState
  current_state_label: string
  subject_type: string
  subject_id: string
  lead_id: string | null
  client_id: string | null
  lot_id: string | null
  development_id: string | null
  owner_id: string | null
  owner_name: string | null
  started_by_id: string | null
  version: number
  completed_at: string | null
  cancelled_at: string | null
  cancelled_reason: string | null
  created_at: string
  updated_at: string
  transitions: WorkflowTransition[]
}

export interface AllowedTransition {
  state: SaleWorkflowState
  label: string
  requires_financial_permission: boolean
}

export interface AllowedTransitionsResponse {
  current_state: string
  current_state_label: string
  allowed: AllowedTransition[]
}
