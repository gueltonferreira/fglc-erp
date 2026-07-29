import { authApi } from '@/services/api'
import type {
  PlatformBrandingResponse,
  PlatformResolveResponse,
  TenantBranding,
  TenantResolutionSource,
  TenantState,
  TenantStatus,
} from '@/types/tenant'

const HEADER_ENABLED = import.meta.env.VITE_TENANT_HEADER_ENABLED === 'true'
const CONFIGURED_SLUG = (import.meta.env.VITE_TENANT_SLUG as string | undefined)?.trim() || null

const INITIAL_STATE: TenantState = {
  id: null,
  slug: null,
  status: 'unknown',
  resolutionSource: 'unknown',
  branding: null,
  loading: true,
  error: null,
}

let cachedState: TenantState = { ...INITIAL_STATE }

export function getTenantStateSnapshot(): TenantState {
  return cachedState
}

export function shouldSendTenantHeader(): boolean {
  return HEADER_ENABLED && Boolean(cachedState.slug || CONFIGURED_SLUG)
}

export function getTenantRequestHeaders(): Record<string, string> {
  if (!shouldSendTenantHeader()) return {}
  const slug = cachedState.slug || CONFIGURED_SLUG
  return slug ? { 'X-Tenant-Slug': slug } : {}
}

function mapBranding(data: PlatformBrandingResponse): TenantBranding {
  return {
    tradeName: data.trade_name,
    primaryColor: data.primary_color,
    logoUrl: data.logo_url ?? undefined,
  }
}

function statusFromResolve(row: PlatformResolveResponse): TenantStatus {
  if (!row.is_active) return 'suspended'
  return 'active'
}

export async function resolveTenantFromPlatform(slug?: string | null): Promise<TenantState> {
  const querySlug = slug?.trim() || CONFIGURED_SLUG
  cachedState = { ...cachedState, loading: true, error: null }

  try {
    if (querySlug) {
      const [brandingRes, resolveRes] = await Promise.all([
        authApi.get<PlatformBrandingResponse>('/platform/branding', {
          params: { tenant: querySlug },
        }),
        authApi.get<PlatformResolveResponse>('/platform/tenants/resolve', {
          params: { slug: querySlug },
        }),
      ])
      const resolved = resolveRes.data
      cachedState = {
        id: resolved.id,
        slug: resolved.slug,
        status: statusFromResolve(resolved),
        resolutionSource: 'query' as TenantResolutionSource,
        branding: mapBranding(brandingRes.data),
        loading: false,
        error: null,
      }
      return cachedState
    }

    const info = await authApi.get<{ default_tenant_slug: string }>('/platform/info')
    const fallbackSlug = info.data.default_tenant_slug
    return resolveTenantFromPlatform(fallbackSlug)
  } catch (err) {
    cachedState = {
      ...cachedState,
      loading: false,
      error: err instanceof Error ? err.message : 'Failed to resolve tenant',
    }
    return cachedState
  }
}

export function resetTenantState(): void {
  cachedState = { ...INITIAL_STATE, loading: false }
}
