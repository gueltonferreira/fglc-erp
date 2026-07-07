import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
  type ReactNode,
} from 'react'
import { authService } from '@/services/auth'
import type { LoginCredentials, RoleCode, User } from '@/types/auth'

interface AuthContextType {
  user: User | null
  permissions: string[]
  role: RoleCode | null
  isLoading: boolean
  isAuthenticated: boolean
  hasPermission: (permission: string) => boolean
  hasAnyPermission: (permissions: string[]) => boolean
  login: (credentials: LoginCredentials) => Promise<void>
  logout: () => Promise<void>
}

const AuthContext = createContext<AuthContextType | undefined>(undefined)

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<User | null>(null)
  const [isLoading, setIsLoading] = useState(true)

  const loadUser = useCallback(async () => {
    if (!authService.isAuthenticated()) {
      setUser(null)
      setIsLoading(false)
      return
    }

    try {
      const userData = await authService.getMe()
      setUser(userData)
    } catch {
      localStorage.removeItem('access_token')
      localStorage.removeItem('refresh_token')
      setUser(null)
    } finally {
      setIsLoading(false)
    }
  }, [])

  useEffect(() => {
    loadUser()
  }, [loadUser])

  const login = useCallback(async (credentials: LoginCredentials) => {
    const tokens = await authService.login(credentials)
    authService.saveTokens(tokens)
    const userData = await authService.getMe()
    setUser(userData)
  }, [])

  const logout = useCallback(async () => {
    await authService.logout()
    setUser(null)
  }, [])

  const permissions = user?.permissions ?? []
  const role = user?.role?.code ?? null

  const hasPermission = useCallback(
    (permission: string) => permissions.includes(permission),
    [permissions]
  )

  const hasAnyPermission = useCallback(
    (required: string[]) => required.some((permission) => permissions.includes(permission)),
    [permissions]
  )

  const value = useMemo(
    () => ({
      user,
      permissions,
      role,
      isLoading,
      isAuthenticated: !!user,
      hasPermission,
      hasAnyPermission,
      login,
      logout,
    }),
    [user, permissions, role, isLoading, hasPermission, hasAnyPermission, login, logout]
  )

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}

export function useAuth() {
  const context = useContext(AuthContext)
  if (context === undefined) {
    throw new Error('useAuth must be used within an AuthProvider')
  }
  return context
}
