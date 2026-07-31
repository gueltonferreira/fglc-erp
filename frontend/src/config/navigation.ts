import type { LucideIcon } from 'lucide-react'
import {
  Building2,
  CalendarDays,
  ClipboardCheck,
  FileText,
  History,
  Kanban,
  LandPlot,
  LayoutDashboard,
  Map,
  Bookmark,
  ScrollText,
  Settings2,
  Target,
  Upload,
  Shield,
  UserCog,
  Users,
  Wallet,
} from 'lucide-react'
import { PERMISSIONS } from '@/types/auth'

export interface NavChildItem {
  title: string
  url: string
}

export interface NavItem {
  title: string
  url: string
  icon: LucideIcon
  permission: string
  keywords?: string[]
  children?: NavChildItem[]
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
        title: 'Serviços Pós-Venda',
        url: '/post-sale/services',
        icon: FileText,
        permission: PERMISSIONS.SERVICES_VIEW,
        keywords: ['duat', 'pos-venda', 'certidao', 'desanexacao'],
      },
      {
        title: 'Biblioteca Documental',
        url: '/documents/library',
        icon: ScrollText,
        permission: PERMISSIONS.DOCUMENTS_VIEW,
        keywords: ['biblioteca', 'documentos', 'arquivo', 'ficheiros'],
      },
      {
        title: 'Recibos',
        url: '/receipts',
        icon: FileText,
        permission: PERMISSIONS.RECEIPTS_VIEW,
        keywords: ['recibo', 'pagamento'],
      },
      {
        title: 'Tarefas financeiras',
        url: '/finance/tasks',
        icon: ClipboardCheck,
        permission: PERMISSIONS.FINANCE_TASKS_VIEW,
        keywords: ['caixa', 'entrada', 'ent', 'fila'],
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
        title: 'Mapa Operacional',
        url: '/map',
        icon: Map,
        permission: PERMISSIONS.MAP_VIEW,
        keywords: ['gis', 'parcelamento', 'lotes', 'mapa', 'operacional', 'google maps'],
      },
      { title: 'Lotes', url: '/lots', icon: LandPlot, permission: PERMISSIONS.LOTS_VIEW },
      { title: 'Clientes', url: '/clients', icon: Users, permission: PERMISSIONS.CLIENTS_VIEW },
    ],
  },
  {
    label: 'Aprovações',
    items: [
      {
        title: 'Caixa de Entrada',
        url: '/approvals/inbox',
        icon: ClipboardCheck,
        permission: PERMISSIONS.APPROVALS_VIEW,
        keywords: ['aprovacao', 'inbox', 'pendente', 'decidir'],
      },
      {
        title: 'Histórico',
        url: '/approvals/history',
        icon: History,
        permission: PERMISSIONS.APPROVALS_VIEW,
        keywords: ['aprovacao', 'historico', 'pedidos'],
      },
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
      {
        title: 'Liquidações',
        url: '/admin/settlements',
        icon: Wallet,
        permission: PERMISSIONS.SETTLEMENTS_VIEW,
        keywords: ['liquidacao', 'settlement', 'empreendimento', 'vila cumbula', 'proprietario'],
      },
      {
        title: 'Auditoria',
        url: '/admin/audit',
        icon: ScrollText,
        permission: PERMISSIONS.AUDIT_VIEW,
        keywords: ['audit', 'log', 'historico', 'rastreio'],
      },
      {
        title: 'Empresa',
        url: '/settings/company',
        icon: Building2,
        permission: PERMISSIONS.SETTINGS_VIEW,
        keywords: ['empresa', 'configuracao', 'branding', 'settings'],
      },
      {
        title: 'Políticas de Aprovação',
        url: '/approvals/admin/policies',
        icon: Settings2,
        permission: PERMISSIONS.APPROVALS_MANAGE,
        keywords: ['aprovacao', 'politica', 'regra'],
      },
      {
        title: 'Escaladas',
        url: '/approvals/admin/escalations',
        icon: Settings2,
        permission: PERMISSIONS.APPROVALS_MANAGE,
        keywords: ['aprovacao', 'escalada', 'sla'],
      },
      {
        title: 'Delegações',
        url: '/approvals/admin/delegations',
        icon: Settings2,
        permission: PERMISSIONS.APPROVALS_MANAGE,
        keywords: ['aprovacao', 'delegacao', 'substituicao'],
      },
    ],
  },
  {
    label: 'Sistema',
    items: [
      { title: 'Utilizadores', url: '/users', icon: UserCog, permission: PERMISSIONS.USERS_VIEW },
      {
        title: 'Perfis',
        url: '/roles',
        icon: Shield,
        permission: PERMISSIONS.ROLES_MANAGE,
        keywords: ['roles', 'perfil', 'permissões', 'rbac'],
      },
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
