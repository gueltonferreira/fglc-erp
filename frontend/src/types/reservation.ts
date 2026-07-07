export interface Reservation {
  id: string
  reservation_number: string
  client_id: string
  lot_id: string
  lead_id: string | null
  workflow_instance_id: string | null
  seller_id: string | null
  valid_until: string | null
  status: string
  notes: string | null
  cancelled_at: string | null
  created_at: string
  updated_at: string
  client_name: string | null
  lot_number: string | null
  development_name: string | null
  seller_name: string | null
}

export interface ReservationInput {
  client_id: string
  lot_id: string
  lead_id?: string | null
  workflow_instance_id?: string | null
  valid_until?: string | null
  notes?: string | null
}
