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
  can_change_price?: boolean
  has_administrative_price_change?: boolean
  price_version?: number
  price_change_history?: DealPriceHistoryEntry[]
  lot_price?: string | null
  price_locked_after_payment?: boolean
}

export interface DealPriceHistoryEntry {
  version: number
  previous_amount?: string | null
  new_amount: string
  previous_down_payment?: string | null
  new_down_payment?: string | null
  user_id?: string | null
  user_email?: string | null
  role?: string | null
  changed_at: string
  reason: string
  workflow_step?: string | null
  workflow_instance_id?: string | null
  contract_id?: string | null
}

export interface ContractCreateRequest extends ContractCreatePayload {
  workflow_instance_id?: string | null
  reservation_id?: string | null
}

export interface ContractUpdatePayload {
  notes?: string | null
  contract_date?: string | null
}

export interface ContractPriceChangePayload {
  total_amount: number
  down_payment?: number
  reason: string
  confirm_significant_deviation?: boolean
}
