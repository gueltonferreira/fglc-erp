import { useQuery } from '@tanstack/react-query'
import { cn } from '@/lib/utils'
import { companySettingsService } from '@/services/companySettings'

interface LogoProps {
  className?: string
  showText?: boolean
  size?: 'sm' | 'md' | 'lg'
}

const sizes = {
  sm: 'h-8 w-8 text-sm',
  md: 'h-9 w-9 text-base',
  lg: 'h-11 w-11 text-lg',
}

function initials(name: string): string {
  const parts = name.trim().split(/\s+/).filter(Boolean)
  if (parts.length === 0) return 'FG'
  if (parts.length === 1) return parts[0].slice(0, 2).toUpperCase()
  return `${parts[0][0]}${parts[1][0]}`.toUpperCase()
}

export function Logo({ className, showText = true, size = 'md' }: LogoProps) {
  const { data: branding } = useQuery({
    queryKey: ['company-branding-public'],
    queryFn: () => companySettingsService.getPublic(),
    staleTime: 5 * 60 * 1000,
    retry: 1,
  })

  const tradeName = branding?.trade_name ?? 'FGLC'
  const legalSubtitle = branding?.legal_name ?? 'ERP Imobiliário'
  const primaryColor = branding?.primary_color

  return (
    <div className={cn('flex items-center gap-2.5', className)}>
      {branding?.logo_url ? (
        <img
          src={branding.logo_url}
          alt={tradeName}
          className={cn('shrink-0 rounded-xl object-contain', sizes[size])}
        />
      ) : (
        <div
          className={cn(
            'flex shrink-0 items-center justify-center rounded-xl font-bold text-white shadow-sm',
            !primaryColor && 'bg-gradient-to-br from-brand-500 to-brand-700',
            sizes[size],
          )}
          style={primaryColor ? { backgroundColor: primaryColor } : undefined}
        >
          {initials(tradeName)}
        </div>
      )}
      {showText && (
        <div className="flex flex-col leading-none">
          <span className="text-sm font-bold tracking-tight text-foreground">{tradeName}</span>
          <span className="text-[11px] font-medium text-muted-foreground">{legalSubtitle}</span>
        </div>
      )}
    </div>
  )
}
