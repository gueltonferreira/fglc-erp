export interface ColumnMapping {
  code: string | null
  block: string | null
  lot_number: string | null
  lot_type: string | null
  width: string | null
  length: string | null
  area: string | null
  price: string | null
  status: string | null
  notes: string | null
}

export interface ImportField {
  key: string
  label: string
}

export interface ParseLotsResponse {
  headers: string[]
  suggested_mapping: ColumnMapping
  total_rows: number
  rows: Record<string, unknown>[]
}

export interface ImportRowError {
  row_number: number
  field: string | null
  message: string
  code: string | null
}

export interface ImportRowPreview {
  row_number: number
  code: string | null
  block: string | null
  lot_number: string | null
  lot_type: string | null
  width: string | null
  length: string | null
  area: string | null
  price: string | null
  status: string | null
  notes: string | null
  valid: boolean
}

export interface ValidateLotsResponse {
  valid: boolean
  total_rows: number
  valid_rows: number
  error_count: number
  errors: ImportRowError[]
  preview: ImportRowPreview[]
}

export interface ImportLotsReport {
  imported: number
  ignored: number
  duplicated: number
  errors: number
  processing_time_ms: number
  error_details: ImportRowError[]
  duplicated_codes: string[]
  imported_codes: string[]
}

export interface ImportLotsResponse {
  report: ImportLotsReport
  development_id: string
  development_name: string | null
}
