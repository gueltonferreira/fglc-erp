export interface Development {
  id: string
  code: string
  name: string
  description: string | null
  address: string | null
  city: string | null
  province: string | null
  country: string
  total_area: string | null
  status: string
  start_date: string | null
  expected_end_date: string | null
  is_active: boolean
  created_at: string
  updated_at: string
  lots_count: number
}

export interface DevelopmentInput {
  code: string
  name: string
  description?: string
  address?: string
  city?: string
  province?: string
  country?: string
  total_area?: number | null
  status?: string
  start_date?: string | null
  expected_end_date?: string | null
  is_active?: boolean
}
