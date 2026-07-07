import { Fragment, useMemo } from 'react'
import { Link, useLocation } from 'react-router-dom'
import { ChevronRight, Home } from 'lucide-react'
import { flattenNav, navigation } from '@/config/navigation'
import { cn } from '@/lib/utils'

const extraLabels: Record<string, string> = {
  crm: 'CRM',
  pipeline: 'Pipeline',
  leads: 'Leads',
  agenda: 'Agenda',
  developments: 'Empreendimentos',
  'design-system': 'Design System',
}

function buildLabelMap() {
  const map: Record<string, string> = {}
  for (const item of flattenNav(navigation)) {
    const segment = item.url.split('/').filter(Boolean).pop()
    if (segment) map[segment] = item.title
  }
  return { ...extraLabels, ...map }
}

export function Breadcrumb() {
  const location = useLocation()
  const labelMap = useMemo(buildLabelMap, [])
  const segments = location.pathname.split('/').filter(Boolean)

  const crumbs = segments.map((segment, index) => {
    const url = '/' + segments.slice(0, index + 1).join('/')
    const label = labelMap[segment] ?? segment.charAt(0).toUpperCase() + segment.slice(1)
    return { url, label, isLast: index === segments.length - 1 }
  })

  return (
    <nav aria-label="breadcrumb" className="flex min-w-0 items-center gap-1.5 text-sm">
      <Link
        to="/dashboard"
        className="flex items-center text-muted-foreground transition-colors hover:text-foreground"
      >
        <Home className="h-4 w-4" />
      </Link>
      {crumbs.map((crumb) => (
        <Fragment key={crumb.url}>
          <ChevronRight className="h-4 w-4 shrink-0 text-muted-foreground/50" />
          {crumb.isLast ? (
            <span className="truncate font-medium text-foreground">{crumb.label}</span>
          ) : (
            <Link
              to={crumb.url}
              className={cn('truncate text-muted-foreground transition-colors hover:text-foreground')}
            >
              {crumb.label}
            </Link>
          )}
        </Fragment>
      ))}
    </nav>
  )
}
