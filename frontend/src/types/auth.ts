export type RoleCode =
  | 'administrador'
  | 'diretor'
  | 'gerente'
  | 'comercial'
  | 'financeiro'
  | 'juridico'
  | 'caixa'
  | string

export interface Permission {
  id: string
  code: string
  name: string
  description: string | null
  module: string
  is_active: boolean
}

export interface Role {
  id: string
  code: RoleCode
  name: string
  description: string | null
  is_active: boolean
  is_system: boolean
  created_at: string
  updated_at: string
}

export interface RoleDetail extends Role {
  permissions: Permission[]
}

export interface User {
  id: string
  email: string
  full_name: string
  phone: string | null
  department: string | null
  position: string | null
  is_active: boolean
  is_superuser: boolean
  role_id: string | null
  role: Role | null
  permissions: string[]
  must_change_password: boolean
  last_login_at: string | null
  locked_until: string | null
  created_at: string
  updated_at: string
}

export interface AuthTokens {
  access_token: string
  refresh_token: string
  token_type: string
  role: RoleCode | null
  permissions: string[]
  must_change_password: boolean
}

export interface LoginCredentials {
  email: string
  password: string
}

export interface ChangePasswordInput {
  current_password: string
  new_password: string
}

export interface UserProfileInput {
  full_name?: string
  phone?: string | null
  department?: string | null
  position?: string | null
}

export const ROLE_LABELS: Record<string, string> = {
  administrador: 'Administrador',
  administrador_empreendimento: 'Administrador de Empreendimento',
  diretor: 'Diretor',
  gerente: 'Gerente',
  comercial: 'Comercial',
  financeiro: 'Financeiro',
  juridico: 'Jurídico',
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
  DEVELOPMENTS_APPROVE: 'developments.approve',
  PLATFORM_TENANTS_MANAGE: 'platform.tenants.manage',
  PLATFORM_ORGANIZATIONS_MANAGE: 'platform.organizations.manage',
  PLATFORM_WORKSPACES_MANAGE: 'platform.workspaces.manage',
  PLATFORM_LICENSING_MANAGE: 'platform.licensing.manage',
  PLATFORM_BRANDING_OWN: 'platform.branding.own',
  PLATFORM_LIMITS_BYPASS: 'platform.limits.bypass',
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
  DOCUMENTS_CREATE: 'documents.create',
  DOCUMENTS_EDIT: 'documents.edit',
  DOCUMENTS_ISSUE: 'documents.issue',
  SERVICES_VIEW: 'services.view',
  SERVICES_CREATE: 'services.create',
  SERVICES_EDIT: 'services.edit',
  SERVICES_CLOSE: 'services.close',
  REPORTS_VIEW: 'reports.view',
  SETTINGS_VIEW: 'settings.view',
  SETTINGS_MANAGE: 'settings.manage',
  AUDIT_VIEW: 'audit.view',
  ROLES_MANAGE: 'roles.manage',
  WORKFLOW_SALES_VIEW: 'workflow.sales.view',
  WORKFLOW_SALES_CREATE: 'workflow.sales.create',
  WORKFLOW_SALES_TRANSITION: 'workflow.sales.transition',
  WORKFLOW_SALES_TRANSITION_FINANCIAL: 'workflow.sales.transition.financial',
  WORKFLOW_SALES_TRANSITION_DELIVERY: 'workflow.sales.transition.delivery',
  WORKFLOW_SALES_CANCEL: 'workflow.sales.cancel',
  DEALS_VIEW: 'deals.view',
  RESERVATIONS_VIEW: 'reservations.view',
  RESERVATIONS_CREATE: 'reservations.create',
  RESERVATIONS_CANCEL: 'reservations.cancel',
  DATA_IMPORT_VIEW: 'data_import.view',
  DATA_IMPORT_EXECUTE: 'data_import.execute',
  APPROVALS_VIEW: 'approvals.view',
  APPROVALS_DECIDE: 'approvals.decide',
  APPROVALS_MANAGE: 'approvals.manage',
  APPROVALS_REQUEST: 'approvals.request',
  NOTIFICATIONS_VIEW: 'notifications.view',
  FINANCE_TASKS_VIEW: 'finance_tasks.view',
  FINANCE_TASKS_CREATE: 'finance_tasks.create',
  FINANCE_TASKS_CONFIRM: 'finance_tasks.confirm',
  DEVELOPMENT_OBLIGATIONS_VIEW: 'development_obligations.view',
  DEVELOPMENT_OBLIGATIONS_CREATE: 'development_obligations.create',
  DEVELOPMENT_OBLIGATIONS_UPDATE: 'development_obligations.update',
  DEVELOPMENT_OBLIGATIONS_DELETE: 'development_obligations.delete',
  DEVELOPMENT_OBLIGATIONS_PAYMENTS: 'development_obligations.payments',
  DEVELOPMENT_OBLIGATIONS_ATTACHMENTS: 'development_obligations.attachments',
  SETTLEMENTS_VIEW: 'settlements.view',
  SETTLEMENTS_PAYMENTS: 'settlements.payments',
  SETTLEMENTS_ATTACHMENTS: 'settlements.attachments',
} as const
