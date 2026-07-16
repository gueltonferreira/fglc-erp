export interface DealStateCount {
  state: string
  label: string
  count: number
}

export interface DashboardStats {
  scope: 'own' | 'company' | string
  developments_count: number
  clients_count: number
  lots_total: number
  lots_available: number
  lots_sold: number
  lots_reserved: number
  lots_in_payment: number
  users_count: number
  leads_count: number
  active_deals_count: number
  active_reservations_count: number
  active_contracts_count: number
  total_received: string
  total_pending: string
  deals_by_state: DealStateCount[]
  pending_services_count: number
  duat_in_progress_count: number
  documentation_issued_count: number
  documentation_pending_count: number
  post_sale_revenue: string
}
