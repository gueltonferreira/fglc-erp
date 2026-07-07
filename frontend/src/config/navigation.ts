import type { LucideIcon } from 'lucide-react'
import {
  Building2,
  CalendarDays,
  FileText,
  Kanban,
  LandPlot,
  LayoutDashboard,
  Map,
  Route,
  Bookmark,
  Target,
  Upload,
  UserCog,
  Users,
} from 'lucide-react'
import { PERMISSIONS } from '@/types/auth'

export interface NavItem {
  title: string
  url: string
  icon: LucideIcon
  permission: string
  keywords?: string[]
}

export interface NavGroup {
  label: string
  items: NavItem[]
}

/** Sprint 2 — CRM Comercial + módulos base */
export const navigation: NavGroup[] = [
  {
    label: 'Principal',
    items: [
      {
        title: 'Dashboard',
        url: '/dashboard',
        icon: LayoutDashboard,
        permission: PERMISSIONS.DASHBOARD_VIEW,
        keywords: ['inicio', 'home', 'painel'],
      },
      {
        title: 'Demo',
        url: '/demo',
        icon: Route,
        permission: PERMISSIONS.WORKFLOW_SALES_VIEW,
        keywords: ['demonstracao', 'fluxo', 'venda', 'vila cumbula', 'seed'],
      },
    ],
  },
  {
    label: 'Comercial',
    items: [
      {
        title: 'Negócios',
        url: '/sales',
        icon: Bookmark,
        permission: PERMISSIONS.WORKFLOW_SALES_VIEW,
        keywords: ['deal', 'negocio', 'venda', 'workflow'],
      },
      {
        title: 'Reservas',
        url: '/reservations',
        icon: LandPlot,
        permission: PERMISSIONS.RESERVATIONS_VIEW,
        keywords: ['reserva', 'bloqueio'],
      },
      {
        title: 'Contratos',
        url: '/contracts',
        icon: FileText,
        permission: PERMISSIONS.CONTRACTS_VIEW,
        keywords: ['contrato', 'venda', 'pagamento'],
      },
      {
        title: 'Recibos',
        url: '/receipts',
        icon: FileText,
        permission: PERMISSIONS.RECEIPTS_VIEW,
        keywords: ['recibo', 'pagamento'],
      },
      {
        title: 'Pipeline',
        url: '/crm/pipeline',
        icon: Kanban,
        permission: PERMISSIONS.LEADS_VIEW,
        keywords: ['funil', 'kanban', 'trello', 'vendas'],
      },
      {
        title: 'Leads',
        url: '/crm/leads',
        icon: Target,
        permission: PERMISSIONS.LEADS_VIEW,
        keywords: ['prospecto', 'lead', 'crm'],
      },
      {
        title: 'Agenda',
        url: '/crm/agenda',
        icon: CalendarDays,
        permission: PERMISSIONS.CRM_AGENDA_VIEW,
        keywords: ['visita', 'reuniao', 'compromisso'],
      },
      {
        title: 'Empreendimentos',
        url: '/developments',
        icon: Building2,
        permission: PERMISSIONS.DEVELOPMENTS_VIEW,
      },
      {
        title: 'Mapa',
        url: '/map',
        icon: Map,
        permission: PERMISSIONS.MAP_VIEW,
        keywords: ['gis', 'parcelamento', 'lotes', 'mapa'],
      },
      { title: 'Clientes', url: '/clients', icon: Users, permission: PERMISSIONS.CLIENTS_VIEW },
      { title: 'Lotes', url: '/lots', icon: LandPlot, permission: PERMISSIONS.LOTS_VIEW },
    ],
  },
  {
    label: 'Administração',
    items: [
      {
        title: 'Importação',
        url: '/admin/import',
        icon: Upload,
        permission: PERMISSIONS.DATA_IMPORT_VIEW,
        keywords: ['import', 'excel', 'lotes', 'dados'],
      },
    ],
  },
  {
    label: 'Sistema',
    items: [
      { title: 'Utilizadores', url: '/users', icon: UserCog, permission: PERMISSIONS.USERS_VIEW },
    ],
  },
]

export function flattenNav(groups: NavGroup[]): NavItem[] {
  const result: NavItem[] = []
  for (const group of groups) {
    for (const item of group.items) {
      result.push(item)
    }
  }
  return result
}
