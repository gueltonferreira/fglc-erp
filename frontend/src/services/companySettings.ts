import { api, authApi } from '@/services/api'

export interface BankAccount {
  bank_name: string
  account_name?: string | null
  account_number: string
  iban?: string | null
  swift?: string | null
  currency: string
  is_default: boolean
}

export interface DocumentNumberingRule {
  prefix: string
  include_year: boolean
  padding: number
}

export interface FinancialDefaults {
  currency_code: string
  currency_symbol: string
  late_penalty_rate: number
  max_installment_months: number
  min_installment_months: number
  reservation_alert_days: number
  interest_type: string
}

export interface ContractTemplates {
  header_html: string
  footer_html: string
  default_body: string
  clauses: unknown[]
}

export interface EmailConfig {
  enabled: boolean
  host: string
  port: number
  username: string
  password: string
  from_email: string
  from_name: string
  use_tls: boolean
  password_configured?: boolean
}

export interface WhatsAppConfig {
  enabled: boolean
  provider: string
  api_url: string
  api_token: string
  phone_number_id: string
  default_from: string
  api_token_configured?: boolean
}

export interface GoogleMapsConfig {
  api_key: string
  map_id: string
  default_center_lat: number
  default_center_lng: number
  default_zoom: number
  api_key_configured?: boolean
}

export interface ApprovalDefaults {
  default_sla_minutes: number
  default_mode: string
  require_discount_approval_pct: number
  auto_execute: boolean
  process_sla_cron_hint: string
}

export interface BackupSettings {
  enabled: boolean
  frequency: string
  retention_days: number
  storage_path: string
  notify_email: string
}

export interface SecuritySettings {
  max_failed_login_attempts: number
  lockout_minutes: number
  session_timeout_minutes: number
  password_min_length: number
  require_password_change_days: number
  max_upload_size_mb: number
}

export interface CompanySettings {
  id: string
  legal_name: string
  trade_name: string
  nuit: string | null
  commercial_registry: string | null
  industry: string | null
  founded_year: number | null
  description: string | null
  logo_url: string | null
  favicon_url: string | null
  primary_color: string
  secondary_color: string
  accent_color: string | null
  address_line1: string | null
  address_line2: string | null
  city: string | null
  province: string | null
  postal_code: string | null
  country: string
  phone: string | null
  mobile: string | null
  email: string | null
  support_email: string | null
  website: string | null
  banking: BankAccount[]
  financial_defaults: FinancialDefaults
  document_numbering: Record<string, DocumentNumberingRule>
  contract_templates: ContractTemplates
  email_config: EmailConfig
  whatsapp_config: WhatsAppConfig
  google_maps_config: GoogleMapsConfig
  approval_defaults: ApprovalDefaults
  backup_settings: BackupSettings
  security_settings: SecuritySettings
  is_active: boolean
  updated_by_id: string | null
  created_at: string
  updated_at: string
}

export interface CompanyBrandingPublic {
  legal_name: string
  trade_name: string
  logo_url: string | null
  favicon_url: string | null
  primary_color: string
  secondary_color: string
  accent_color: string | null
  phone: string | null
  email: string | null
  website: string | null
  country: string
}

export type CompanySettingsUpdate = Partial<
  Omit<CompanySettings, 'id' | 'is_active' | 'updated_by_id' | 'created_at' | 'updated_at'>
>

export type CompanySettingsSection =
  | 'banking'
  | 'financial-defaults'
  | 'document-numbering'
  | 'contract-templates'
  | 'email'
  | 'whatsapp'
  | 'google-maps'
  | 'approval-defaults'
  | 'backup'
  | 'security'

export const companySettingsService = {
  getPublic: () =>
    authApi.get<CompanyBrandingPublic>('/company-settings/public').then((r) => r.data),

  get: () => api.get<CompanySettings>('/company-settings').then((r) => r.data),

  update: (payload: CompanySettingsUpdate) =>
    api.put<CompanySettings>('/company-settings', payload).then((r) => r.data),

  updateSection: (section: CompanySettingsSection, data: Record<string, unknown>) =>
    api
      .patch<CompanySettings>(`/company-settings/sections/${section}`, { data })
      .then((r) => r.data),
}
