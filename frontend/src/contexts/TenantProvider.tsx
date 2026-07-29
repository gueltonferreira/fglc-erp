import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
  type ReactNode,
} from 'react'
import {
  getTenantStateSnapshot,
  resolveTenantFromPlatform,
  resetTenantState,
} from '@/services/tenant'
import type { TenantState } from '@/types/tenant'

interface TenantContextValue extends TenantState {
  refresh: () => Promise<TenantState>
}

const TenantCtx = createContext<TenantContextValue | undefined>(undefined)

export function TenantProvider({ children }: { children: ReactNode }) {
  const [state, setState] = useState<TenantState>(() => ({
    ...getTenantStateSnapshot(),
    loading: true,
  }))

  const refresh = useCallback(async () => {
    const next = await resolveTenantFromPlatform()
    setState(next)
    return next
  }, [])

  useEffect(() => {
    void refresh()
    return () => {
      resetTenantState()
    }
  }, [refresh])

  const value = useMemo<TenantContextValue>(
    () => ({
      ...state,
      refresh,
    }),
    [state, refresh]
  )

  return <TenantCtx.Provider value={value}>{children}</TenantCtx.Provider>
}

export function useTenant(): TenantContextValue {
  const ctx = useContext(TenantCtx)
  if (!ctx) {
    throw new Error('useTenant must be used within TenantProvider')
  }
  return ctx
}
