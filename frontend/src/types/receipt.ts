export interface Receipt {
  id: string
  receipt_number: string
  payment_id: string
  issued_by_id: string | null
  issued_at: string
  amount: string
  status: string
  contract_number: string | null
  client_name: string | null
  installment_number: number | null
  payment_method?: string | null
  notes?: string | null
  issued_by_name?: string | null
}
