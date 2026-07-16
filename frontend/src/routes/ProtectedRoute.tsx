import { Navigate, Outlet, useLocation } from 'react-router-dom'
import { useAuth } from '@/contexts/AuthContext'
import { LoadingScreen } from '@/components/feedback/LoadingScreen'

interface ProtectedRouteProps {
  permission?: string
  allowPasswordChange?: boolean
}

export function ProtectedRoute({ permission, allowPasswordChange = false }: ProtectedRouteProps) {
  const { isAuthenticated, isLoading, hasPermission, mustChangePassword } = useAuth()
  const location = useLocation()
  const onChangePassword = location.pathname === '/change-password'

  if (isLoading) {
    return <LoadingScreen message="A preparar o seu espaço de trabalho..." />
  }

  if (!isAuthenticated) {
    return <Navigate to="/login" replace />
  }

  if (mustChangePassword && !onChangePassword && !allowPasswordChange) {
    return <Navigate to="/change-password" replace />
  }

  if (!mustChangePassword && onChangePassword) {
    return <Navigate to="/dashboard" replace />
  }

  if (permission && !hasPermission(permission)) {
    return <Navigate to="/dashboard" replace />
  }

  return <Outlet />
}

export function PublicRoute() {
  const { isAuthenticated, isLoading, mustChangePassword } = useAuth()

  if (isLoading) {
    return <LoadingScreen />
  }

  if (isAuthenticated) {
    return <Navigate to={mustChangePassword ? '/change-password' : '/dashboard'} replace />
  }

  return <Outlet />
}
