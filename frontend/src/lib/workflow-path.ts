/** Detecção do caminho de pagamento — espelha backend sale_lot_paths.py */
import type { Contract } from '@/types/sales'
import type { WorkflowInstance, WorkflowTransition } from '@/types/workflow'

export type SalePaymentPath = 'partial' | 'full_cash'

export const PARTIAL_ONLY_STATES = ['entrada_recebida', 'payment_plan', 'in_payment'] as const

export const FULL_CASH_PATH = [
  'lead',
  'visit_scheduled',
  'visit_completed',
  'qualified',
  'reservation',
  'paid_off',
  'contract_signed',
  'lot_delivered',
  'documentation',
  'completed',
] as const

export const PARTIAL_PATH = [
  'lead',
  'visit_scheduled',
  'visit_completed',
  'qualified',
  'reservation',
  'entrada_recebida',
  'contract_signed',
  'payment_plan',
  'in_payment',
  'paid_off',
  'lot_delivered',
  'documentation',
  'completed',
] as const

export function hasFullCashTransition(transitions: WorkflowTransition[]): boolean {
  return transitions.some(
    (transition) =>
      transition.from_state === 'reservation' && transition.to_state === 'paid_off',
  )
}

export function resolvePaymentPath(
  workflow: WorkflowInstance,
  contract: Contract | null | undefined,
): SalePaymentPath {
  if (hasFullCashTransition(workflow.transitions)) {
    return 'full_cash'
  }
  if (PARTIAL_ONLY_STATES.includes(workflow.current_state as (typeof PARTIAL_ONLY_STATES)[number])) {
    return 'partial'
  }
  if (contract?.sale_modality === 'cash') {
    return 'full_cash'
  }
  return 'partial'
}

export function isFullCashPath(path: SalePaymentPath): boolean {
  return path === 'full_cash'
}

export function workflowStepsForPath(path: SalePaymentPath): readonly string[] {
  return path === 'full_cash' ? FULL_CASH_PATH : PARTIAL_PATH
}

export function shouldShowInstallmentUi(path: SalePaymentPath, currentState: string): boolean {
  if (isFullCashPath(path)) return false
  return ['reservation', 'entrada_recebida', 'contract_signed', 'payment_plan', 'in_payment'].includes(
    currentState,
  )
}

export function reservationUsesFullSettlement(
  path: SalePaymentPath,
  contract: Contract | null | undefined,
): boolean {
  return isFullCashPath(path) || contract?.sale_modality === 'cash'
}
