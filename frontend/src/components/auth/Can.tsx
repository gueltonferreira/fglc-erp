import type { ReactNode } from 'react'
import { usePermission } from '@/hooks/usePermission'

interface CanProps {
  permission?: string
  anyOf?: string[]
  children: ReactNode
  fallback?: ReactNode
}

export function Can({ permission, anyOf, children, fallback = null }: CanProps) {
  const { hasPermission, hasAnyPermission } = usePermission()

  if (permission && !hasPermission(permission)) {
    return <>{fallback}</>
  }

  if (anyOf && !hasAnyPermission(anyOf)) {
    return <>{fallback}</>
  }

  return <>{children}</>
}
