import { motion } from 'framer-motion'
import { Logo } from '@/components/common/Logo'
import { Skeleton } from '@/components/ui/skeleton'
import { cn } from '@/lib/utils'

export function LoadingScreen({ message = 'A carregar…' }: { message?: string }) {
  return (
    <div
      className="flex min-h-screen flex-col items-center justify-center gap-6 bg-background"
      role="status"
      aria-live="polite"
      aria-busy="true"
    >
      <motion.div
        initial={{ scale: 0.9, opacity: 0 }}
        animate={{ scale: 1, opacity: 1 }}
        transition={{ duration: 0.3 }}
      >
        <Logo size="lg" showText={false} />
      </motion.div>
      <div className="flex flex-col items-center gap-3">
        <div className="h-1 w-40 overflow-hidden rounded-full bg-muted">
          <motion.div
            className="h-full w-1/2 rounded-full bg-primary"
            animate={{ x: ['-100%', '200%'] }}
            transition={{ repeat: Infinity, duration: 1.1, ease: 'easeInOut' }}
          />
        </div>
        <p className="text-sm text-muted-foreground">{message}</p>
      </div>
    </div>
  )
}

export function InlineLoader({
  message,
  className,
}: {
  message?: string
  className?: string
}) {
  return (
    <div
      className={cn('flex items-center justify-center gap-3 py-16 text-sm text-muted-foreground', className)}
      role="status"
      aria-live="polite"
      aria-busy="true"
    >
      <span
        className="h-4 w-4 animate-spin rounded-full border-2 border-muted border-t-primary"
        aria-hidden
      />
      {message ?? 'A carregar…'}
    </div>
  )
}

export function DetailPageSkeleton({ className }: { className?: string }) {
  return (
    <div className={cn('space-y-6', className)} aria-busy="true" aria-label="A carregar página">
      <div className="flex items-center gap-3">
        <Skeleton className="h-9 w-9 rounded-lg" />
        <div className="space-y-2">
          <Skeleton className="h-7 w-56" />
          <Skeleton className="h-4 w-40" />
        </div>
      </div>
      <div className="grid gap-4 lg:grid-cols-3">
        <Skeleton className="h-40 rounded-xl lg:col-span-2" />
        <Skeleton className="h-40 rounded-xl" />
      </div>
      <Skeleton className="h-64 rounded-xl" />
    </div>
  )
}

export function MapSkeleton({ className }: { className?: string }) {
  return (
    <div
      className={cn(
        'flex h-full min-h-[420px] flex-col items-center justify-center gap-4 rounded-xl border bg-muted/20 p-8',
        className,
      )}
      role="status"
      aria-live="polite"
      aria-busy="true"
    >
      <Skeleton className="h-full w-full min-h-[360px] rounded-lg" />
      <p className="text-sm text-muted-foreground">A carregar mapa e parcelamento…</p>
    </div>
  )
}
