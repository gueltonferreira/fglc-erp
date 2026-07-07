export interface DealStateCount {
  state: string
  label: string
  count: number
}

export interface DashboardStats {
  developments_count: number
  clients_count: number
  lots_total: number
  lots_available: number
  lots_sold: number
  lots_reserved: number
  users_count: number
  leads_count: number
  active_deals_count: number
  active_reservations_count: number
  active_contracts_count: number
  total_received: string
  total_pending: string
  deals_by_state: DealStateCount[]
}
