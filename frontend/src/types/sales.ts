import type { WorkflowInstance } from '@/types/workflow'

export type SaleModality = 'cash' | 'installment'

export interface Payment {
  id: string
  payment_number: string
  installment_number: number | null
  due_date: string
  original_amount?: string
  amount_due: string
  current_balance?: string
  amount_paid: string
  accrued_interest?: string
  penalty_amount?: string
  discount_amount?: string
  status: string
  paid_at: string | null
  liquidated_at?: string | null
  payment_method: string | null
  bank_reference: string | null
  notes?: string | null
  sort_order?: number
}

export interface Receivable {
  id: string
  reference_number: string
  contract_id: string
  payment_id: string
  principal_balance: string
  interest_balance: string
  penalty_balance: string
  discount_amount: string
  total_balance: string
  due_date: string
  origin: string
  status: string
  days_overdue: number
  payment_number?: string | null
  installment_number?: number | null
}

export interface PlanItem {
  installment_number: number | null
  due_date: string
  amount_due: number
  notes?: string | null
  sort_order?: number
}

export interface Receipt {
  id: string
  receipt_number: string
  amount: string
  issued_at: string
  status: string
}

export interface Contract {
  id: string
  contract_number: string
  sale_modality: SaleModality
  client_id: string
  lot_id: string
  workflow_instance_id: string | null
  contract_date: string
  total_amount: string
  down_payment: string
  installment_count: number
  status: string
  signed_at: string | null
  payments: Payment[]
  can_change_price?: boolean
  has_administrative_price_change?: boolean
  price_version?: number
  price_change_history?: import('@/types/contract').DealPriceHistoryEntry[]
  lot_price?: string | null
  price_locked_after_payment?: boolean
}

export interface ContractSummary {
  total_amount: string
  total_paid: string
  total_due: string
  balance: string
  total_penalties?: string
  total_interest?: string
  total_outstanding?: string
  is_fully_paid: boolean
  down_payment_paid: boolean
  payments_count: number
  paid_count: number
  overdue_count?: number
  open_receivables_count?: number
}

export interface SaleListItem {
  id: string
  reference_number: string
  current_state: string
  current_state_label: string
  lead_id: string | null
  client_id: string | null
  client_name: string | null
  lot_id: string | null
  lot_number: string | null
  development_name: string | null
  contract_id: string | null
  contract_number: string | null
  contract_status: string | null
  total_amount: string | null
  total_paid: string | null
  created_at: string
  updated_at: string
}

export interface SaleListResponse {
  items: SaleListItem[]
  total: number
  skip: number
  limit: number
}

export interface SaleDetail {
  workflow: WorkflowInstance
  contract: Contract | null
  summary: ContractSummary | null
  settlement?: import('@/services/settlements').Settlement | null
}

export interface ContractCreatePayload {
  sale_modality: SaleModality
  total_amount?: number
  down_payment: number
  installment_count: number
  contract_date?: string
  notes?: string
  confirm_significant_deviation?: boolean
}

export interface PaymentRegisterPayload {
  amount_paid: number
  payment_method?: string
  bank_reference?: string
  notes?: string
}

export interface PaymentRegisterResponse {
  payment: Payment
  receipt: Receipt
}
