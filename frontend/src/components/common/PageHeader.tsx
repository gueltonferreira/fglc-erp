import type { ReactNode } from 'react'
import { cn } from '@/lib/utils'

interface PageHeaderProps {
  title: string
  description?: string
  actions?: ReactNode
  className?: string
  size?: 'default' | 'compact'
}

export function PageHeader({ title, description, actions, className, size = 'default' }: PageHeaderProps) {
  return (
    <div
      className={cn(
        'flex flex-col gap-4 sm:flex-row sm:items-start sm:justify-between',
        size === 'compact' && 'gap-3',
        className,
      )}
    >
      <div className="min-w-0 space-y-1">
        <h1
          className={cn(
            'font-semibold tracking-tight text-foreground',
            size === 'compact' ? 'text-xl' : 'text-2xl sm:text-[1.65rem]',
          )}
        >
          {title}
        </h1>
        {description && (
          <p className="max-w-2xl text-sm leading-relaxed text-muted-foreground">{description}</p>
        )}
      </div>
      {actions && (
        <div className="flex shrink-0 flex-wrap items-center gap-2 sm:justify-end">{actions}</div>
      )}
    </div>
  )
}
