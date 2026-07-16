export type SaleWorkflowState =
  | 'lead'
  | 'visit_scheduled'
  | 'visit_completed'
  | 'qualified'
  | 'reservation'
  | 'entrada_recebida'
  | 'contract_signed'
  | 'payment_plan'
  | 'in_payment'
  | 'paid_off'
  | 'lot_delivered'
  | 'documentation'
  | 'completed'
  | 'cancelled'

export const SALE_WORKFLOW_STATE_LABELS: Record<SaleWorkflowState, string> = {
  lead: 'Lead',
  visit_scheduled: 'Visita Agendada',
  visit_completed: 'Visita Realizada',
  qualified: 'Qualificado',
  reservation: 'Reserva',
  entrada_recebida: 'Entrada',
  contract_signed: 'Contrato',
  payment_plan: 'Plano de Pagamentos',
  in_payment: 'Pagamentos',
  paid_off: 'Quitação',
  lot_delivered: 'Entrega do Lote',
  documentation: 'Documentação',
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

export interface FinanceTaskSummary {
  id: string
  task_code: string
  task_type: string
  status: string
  responsible_department: string
  expected_amount: string
  payment_modality: string
  created_at: string
}

export interface WorkflowCommand {
  workflow_id: string
  current_state: string
  current_state_label: string
  action_label: string
  can_advance: boolean
  requires_payload:
    | 'lot'
    | 'contract'
    | 'contract_payment'
    | 'contract_handoff'
    | 'finance_handoff'
    | 'payment'
    | null
  blockers: string[]
  next_state: string | null
  required_permission: string | null
  finance_task?: FinanceTaskSummary | null
}

export interface WorkflowAdvanceRequest {
  expected_state: string
  observations?: string
  document_ids?: string[]
  metadata?: Record<string, unknown>
  lot_id?: string
  contract?: {
    sale_modality: 'cash' | 'installment'
    down_payment: number
    installment_count: number
    contract_date?: string
    notes?: string
  }
  payment?: {
    amount_paid: number
    payment_method?: string
    bank_reference?: string
    notes?: string
  }
}

export interface WorkflowAdvanceResult {
  workflow: WorkflowInstance
  operations: string[]
  advanced: boolean
  message: string | null
}

export interface WorkflowAvailableLot {
  id: string
  development_id: string
  lot_number: string
  block: string | null
  lot_type: string
  width: string | null
  length: string | null
  area: string
  price: string
  status: string
  registry_number: string | null
  development_name: string | null
  development_code: string | null
}

export interface WorkflowAvailableLotsResponse {
  items: WorkflowAvailableLot[]
  total: number
  development_id: string | null
  development_name: string | null
  fallback_all_developments: boolean
}
