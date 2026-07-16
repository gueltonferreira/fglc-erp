import type { LucideIcon } from 'lucide-react'
import { AlertCircle } from 'lucide-react'
import type { ReactNode } from 'react'
import { EmptyState } from '@/components/common/EmptyState'
import { DetailPageSkeleton, InlineLoader } from '@/components/feedback/LoadingScreen'
import { Button } from '@/components/ui/button'
import { cn } from '@/lib/utils'

interface PageStateProps {
  loading?: boolean
  error?: boolean
  empty?: boolean
  loadingMessage?: string
  errorTitle?: string
  errorDescription?: string
  emptyTitle?: string
  emptyDescription?: string
  emptyIcon?: LucideIcon
  emptyAction?: ReactNode
  onRetry?: () => void
  children?: ReactNode
  className?: string
  skeleton?: 'inline' | 'detail'
}

export function PageState({
  loading,
  error,
  empty,
  loadingMessage,
  errorTitle = 'Não foi possível carregar',
  errorDescription = 'Ocorreu um erro ao obter os dados. Tente novamente.',
  emptyTitle = 'Sem registos',
  emptyDescription = 'Ainda não existem dados para apresentar.',
  emptyIcon,
  emptyAction,
  onRetry,
  children,
  className,
  skeleton = 'inline',
}: PageStateProps) {
  if (loading) {
    return skeleton === 'detail' ? (
      <DetailPageSkeleton className={className} />
    ) : (
      <InlineLoader message={loadingMessage} className={className} />
    )
  }

  if (error) {
    return (
      <div className={cn('py-8', className)} role="alert">
        <EmptyState
          icon={AlertCircle}
          title={errorTitle}
          description={errorDescription}
          action={
            onRetry ? (
              <Button variant="outline" size="sm" onClick={onRetry}>
                Tentar novamente
              </Button>
            ) : undefined
          }
        />
      </div>
    )
  }

  if (empty) {
    return (
      <div className={className}>
        <EmptyState
          icon={emptyIcon}
          title={emptyTitle}
          description={emptyDescription}
          action={emptyAction}
        />
      </div>
    )
  }

  return <>{children}</>
}
