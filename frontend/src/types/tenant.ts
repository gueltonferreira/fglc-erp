/** Tenant context types for Zentra multi-tenancy foundations (Phase 2.1). */

export type TenantStatus = 'active' | 'suspended' | 'terminated' | 'trial' | 'unknown'

export type TenantResolutionSource =
  | 'platform_route'
  | 'domain'
  | 'jwt_claim'
  | 'header'
  | 'query'
  | 'legacy_fallback'
  | 'unknown'

export interface TenantBranding {
  tradeName?: string
  primaryColor?: string
  logoUrl?: string
}

export interface TenantState {
  id: string | null
  slug: string | null
  status: TenantStatus
  resolutionSource: TenantResolutionSource
  branding: TenantBranding | null
  loading: boolean
  error: string | null
}

export interface PlatformBrandingResponse {
  tenant_slug: string
  trade_name: string
  primary_color: string
  logo_url?: string | null
}

export interface PlatformResolveResponse {
  id: string
  slug: string
  name: string
  client_pack: string
  is_active: boolean
}
