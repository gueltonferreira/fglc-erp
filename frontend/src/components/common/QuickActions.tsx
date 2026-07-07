import { useNavigate } from 'react-router-dom'
import { Building2, Kanban, LandPlot, Plus, Target, UserCog, UserPlus } from 'lucide-react'
import { Button } from '@/components/ui/button'
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuLabel,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from '@/components/ui/dropdown-menu'
import { useAuth } from '@/contexts/AuthContext'
import { PERMISSIONS } from '@/types/auth'

const actions = [
  { label: 'Novo lead', icon: Target, url: '/crm/leads', permission: PERMISSIONS.LEADS_CREATE },
  { label: 'Pipeline', icon: Kanban, url: '/crm/pipeline', permission: PERMISSIONS.LEADS_VIEW },
  { label: 'Novo empreendimento', icon: Building2, url: '/developments', permission: PERMISSIONS.DEVELOPMENTS_CREATE },
  { label: 'Novo lote', icon: LandPlot, url: '/lots', permission: PERMISSIONS.LOTS_CREATE },
  { label: 'Novo utilizador', icon: UserCog, url: '/users', permission: PERMISSIONS.USERS_CREATE },
]

export function QuickActions() {
  const navigate = useNavigate()
  const { hasPermission } = useAuth()
  const available = actions.filter((action) => hasPermission(action.permission))

  if (available.length === 0) return null

  return (
    <DropdownMenu>
      <DropdownMenuTrigger asChild>
        <Button size="sm" className="gap-1.5">
          <Plus className="h-4 w-4" />
          <span className="hidden sm:inline">Criar</span>
        </Button>
      </DropdownMenuTrigger>
      <DropdownMenuContent align="end" className="w-56">
        <DropdownMenuLabel>Ações rápidas</DropdownMenuLabel>
        <DropdownMenuSeparator />
        {available.map((action) => (
          <DropdownMenuItem key={action.label} onClick={() => navigate(action.url)}>
            <action.icon />
            {action.label}
          </DropdownMenuItem>
        ))}
      </DropdownMenuContent>
    </DropdownMenu>
  )
}
