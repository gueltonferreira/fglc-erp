import type { ContractCreatePayload, ContractSummary, Payment } from '@/types/sales'

export type ContractStatus = 'draft' | 'signed' | 'active' | 'paid_off' | 'cancelled'

export const CONTRACT_STATUS_LABELS: Record<ContractStatus, string> = {
  draft: 'Rascunho',
  signed: 'Assinado',
  active: 'Activo',
  paid_off: 'Concluído',
  cancelled: 'Cancelado',
}

export const CONTRACT_MODALITY_LABELS: Record<string, string> = {
  cash: 'À vista',
  installment: 'Prestações',
}

export interface ContractListItem {
  id: string
  contract_number: string
  status: ContractStatus
  sale_modality: string
  contract_date: string
  client_id: string
  client_name: string | null
  lot_id: string
  lot_number: string | null
  development_name: string | null
  workflow_instance_id: string | null
  workflow_reference_number: string | null
  total_amount: string
  total_paid: string
  balance: string
  created_at: string
  updated_at: string
}

export interface ContractDetail {
  id: string
  contract_number: string
  sale_modality: string
  client_id: string
  lot_id: string
  workflow_instance_id: string | null
  contract_date: string
  total_amount: string
  down_payment: string
  installment_count: number
  status: ContractStatus
  signed_at: string | null
  cancelled_at: string | null
  notes: string | null
  client_name: string | null
  lot_number: string | null
  development_name: string | null
  workflow_reference_number: string | null
  seller_name: string | null
  payments: Payment[]
  summary: ContractSummary
}

export interface ContractCreateRequest extends ContractCreatePayload {
  workflow_instance_id?: string | null
  reservation_id?: string | null
}

export interface ContractUpdatePayload {
  notes?: string | null
  contract_date?: string | null
}
