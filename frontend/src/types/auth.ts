export type RoleCode = 'administrador' | 'gerente' | 'comercial' | 'caixa'

export interface Role {
  id: string
  code: RoleCode
  name: string
  description: string | null
  is_active: boolean
  created_at: string
  updated_at: string
}

export interface User {
  id: string
  email: string
  full_name: string
  is_active: boolean
  is_superuser: boolean
  role_id: string | null
  role: Role | null
  permissions: string[]
  created_at: string
  updated_at: string
}

export interface AuthTokens {
  access_token: string
  refresh_token: string
  token_type: string
  role: RoleCode | null
  permissions: string[]
}

export interface LoginCredentials {
  email: string
  password: string
}

export const ROLE_LABELS: Record<RoleCode, string> = {
  administrador: 'Administrador',
  gerente: 'Gerente',
  comercial: 'Comercial',
  caixa: 'Caixa',
}

export const PERMISSIONS = {
  DASHBOARD_VIEW: 'dashboard.view',
  USERS_VIEW: 'users.view',
  USERS_CREATE: 'users.create',
  USERS_UPDATE: 'users.update',
  USERS_DELETE: 'users.delete',
  DEVELOPMENTS_VIEW: 'developments.view',
  DEVELOPMENTS_CREATE: 'developments.create',
  DEVELOPMENTS_UPDATE: 'developments.update',
  DEVELOPMENTS_DELETE: 'developments.delete',
  CLIENTS_VIEW: 'clients.view',
  CLIENTS_CREATE: 'clients.create',
  CLIENTS_UPDATE: 'clients.update',
  CLIENTS_DELETE: 'clients.delete',
  LEADS_VIEW: 'leads.view',
  LEADS_CREATE: 'leads.create',
  LEADS_UPDATE: 'leads.update',
  LEADS_DELETE: 'leads.delete',
  LEADS_CONVERT: 'leads.convert',
  CRM_AGENDA_VIEW: 'crm.agenda.view',
  CRM_AGENDA_MANAGE: 'crm.agenda.manage',
  CRM_CONTACTS_VIEW: 'crm.contacts.view',
  CRM_CONTACTS_CREATE: 'crm.contacts.create',
  CRM_FOLLOW_UPS_VIEW: 'crm.follow_ups.view',
  CRM_FOLLOW_UPS_MANAGE: 'crm.follow_ups.manage',
  CRM_REMINDERS_VIEW: 'crm.reminders.view',
  CRM_REMINDERS_MANAGE: 'crm.reminders.manage',
  LOTS_VIEW: 'lots.view',
  LOTS_CREATE: 'lots.create',
  LOTS_UPDATE: 'lots.update',
  LOTS_DELETE: 'lots.delete',
  MAP_VIEW: 'map.view',
  CONTRACTS_VIEW: 'contracts.view',
  CONTRACTS_CREATE: 'contracts.create',
  CONTRACTS_UPDATE: 'contracts.update',
  CONTRACTS_CANCEL: 'contracts.cancel',
  RECEIVABLES_VIEW: 'receivables.view',
  CASH_VIEW: 'cash.view',
  PAYMENTS_VIEW: 'payments.view',
  PAYMENTS_CREATE: 'payments.create',
  RECEIPTS_VIEW: 'receipts.view',
  DOCUMENTS_VIEW: 'documents.view',
  REPORTS_VIEW: 'reports.view',
  SETTINGS_VIEW: 'settings.view',
  AUDIT_VIEW: 'audit.view',
  ROLES_MANAGE: 'roles.manage',
  WORKFLOW_SALES_VIEW: 'workflow.sales.view',
  WORKFLOW_SALES_CREATE: 'workflow.sales.create',
  WORKFLOW_SALES_TRANSITION: 'workflow.sales.transition',
  WORKFLOW_SALES_TRANSITION_FINANCIAL: 'workflow.sales.transition.financial',
  WORKFLOW_SALES_CANCEL: 'workflow.sales.cancel',
  DEALS_VIEW: 'deals.view',
  RESERVATIONS_VIEW: 'reservations.view',
  RESERVATIONS_CREATE: 'reservations.create',
  RESERVATIONS_CANCEL: 'reservations.cancel',
  DATA_IMPORT_VIEW: 'data_import.view',
  DATA_IMPORT_EXECUTE: 'data_import.execute',
} as const
