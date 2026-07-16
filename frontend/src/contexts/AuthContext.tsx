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
import { clearSession, getAccessToken } from '@/services/api'
import type { LoginCredentials, RoleCode, User } from '@/types/auth'

interface AuthContextType {
  user: User | null
  permissions: string[]
  role: RoleCode | null
  isLoading: boolean
  isAuthenticated: boolean
  mustChangePassword: boolean
  hasPermission: (permission: string) => boolean
  hasAnyPermission: (permissions: string[]) => boolean
  login: (credentials: LoginCredentials) => Promise<User>
  logout: () => Promise<void>
  refreshUser: () => Promise<User | null>
}

const AuthContext = createContext<AuthContextType | undefined>(undefined)

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<User | null>(null)
  const [isLoading, setIsLoading] = useState(true)

  const loadUser = useCallback(async () => {
    if (!getAccessToken()) {
      setUser(null)
      setIsLoading(false)
      return null
    }

    try {
      const userData = await authService.getMe()
      setUser(userData)
      return userData
    } catch {
      setUser(null)
      if (getAccessToken()) clearSession()
      return null
    } finally {
      setIsLoading(false)
    }
  }, [])

  useEffect(() => {
    void loadUser()
  }, [loadUser])

  const login = useCallback(async (credentials: LoginCredentials) => {
    const tokens = await authService.login(credentials)
    authService.saveTokens(tokens)
    const userData = await authService.getMe()
    setUser(userData)
    return userData
  }, [])

  const logout = useCallback(async () => {
    await authService.logout()
    setUser(null)
  }, [])

  const refreshUser = useCallback(async () => {
    if (!getAccessToken()) {
      setUser(null)
      return null
    }
    const userData = await authService.getMe()
    setUser(userData)
    return userData
  }, [])

  const permissions = user?.permissions ?? []
  const role = user?.role?.code ?? null
  const mustChangePassword = Boolean(user?.must_change_password)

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
      mustChangePassword,
      hasPermission,
      hasAnyPermission,
      login,
      logout,
      refreshUser,
    }),
    [
      user,
      permissions,
      role,
      isLoading,
      mustChangePassword,
      hasPermission,
      hasAnyPermission,
      login,
      logout,
      refreshUser,
    ]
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
