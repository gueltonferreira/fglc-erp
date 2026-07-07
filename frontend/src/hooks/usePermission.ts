import { useAuth } from '@/contexts/AuthContext'

export function usePermission() {
  const { permissions, hasPermission, hasAnyPermission, role } = useAuth()

  return {
    permissions,
    role,
    hasPermission,
    hasAnyPermission,
  }
}
