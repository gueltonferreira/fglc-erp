export interface Lot {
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
  has_geometry?: boolean
  coordinates: Record<string, unknown> | null
  notes: string | null
  created_at: string
  updated_at: string
  development_name: string | null
  development_code: string | null
}

export interface LotInput {
  development_id: string
  lot_number: string
  block?: string
  lot_type?: string
  width?: number
  length?: number
  area: number
  price: number
  status?: string
  registry_number?: string
  notes?: string
}

export const LOT_STATUSES = ['available', 'reserved', 'in_payment', 'sold', 'cancelled', 'blocked'] as const
export const LOT_STATUS_LABELS: Record<string, string> = {
  available: 'Disponível',
  reserved: 'Reservado',
  in_payment: 'Em Pagamento',
  sold: 'Quitado',
  cancelled: 'Cancelado',
  blocked: 'Bloqueado',
}

export const LOT_TYPES = ['residential', 'commercial', 'mixed'] as const
export const LOT_TYPE_LABELS: Record<string, string> = {
  residential: 'Residencial',
  commercial: 'Comercial',
  mixed: 'Misto',
}
