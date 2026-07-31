export interface Client {
  id: string
  client_number: string
  full_name: string
  document_type: string | null
  document_number: string | null
  tax_number: string | null
  email: string | null
  phone: string | null
  alternate_phone: string | null
  address: string | null
  city: string | null
  province: string | null
  country: string
  notes: string | null
  is_active: boolean
  created_at: string
  updated_at: string
}

export interface ClientInput {
  client_number?: string
  full_name: string
  document_type?: string
  document_number?: string
  tax_number?: string
  email?: string
  phone?: string
  alternate_phone?: string
  address?: string
  city?: string
  province?: string
  country?: string
  notes?: string
  is_active?: boolean
}
