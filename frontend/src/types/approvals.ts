export type ApprovalStatus =
  | 'pending'
  | 'approved'
  | 'rejected'
  | 'executed'
  | 'expired'
  | 'escalated'
  | 'cancelled'

export type StepStatus = 'waiting' | 'pending' | 'approved' | 'rejected' | 'skipped'

export type ApprovalMode = 'sequential' | 'parallel'

export const APPROVAL_STATUS_LABELS: Record<ApprovalStatus, string> = {
  pending: 'Pendente',
  approved: 'Aprovado',
  rejected: 'Rejeitado',
  executed: 'Executado',
  expired: 'Expirado',
  escalated: 'Escalado',
  cancelled: 'Cancelado',
}

export const STEP_STATUS_LABELS: Record<StepStatus, string> = {
  waiting: 'Aguardando',
  pending: 'Pendente',
  approved: 'Aprovado',
  rejected: 'Rejeitado',
  skipped: 'Ignorado',
}

export const APPROVAL_MODE_LABELS: Record<ApprovalMode, string> = {
  sequential: 'Sequencial',
  parallel: 'Paralelo',
}

export const RESOLVER_TYPE_LABELS: Record<string, string> = {
  role: 'Perfil',
  user: 'Utilizador',
  department: 'Departamento',
  permission: 'Permissão',
}
