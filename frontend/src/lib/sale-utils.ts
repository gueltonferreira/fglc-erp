import { formatMetical } from '@/lib/locale'
import {
  PARTIAL_PATH,
  type SalePaymentPath,
  workflowStepsForPath,
} from '@/lib/workflow-path'
import { SALE_WORKFLOW_STATE_LABELS, type SaleWorkflowState } from '@/types/workflow'
import { cn } from '@/lib/utils'

const MAIN_PATH: SaleWorkflowState[] = [...PARTIAL_PATH]

/** Estados legados ainda presentes em dados antigos */
const LEGACY_STATE_INDEX: Record<string, number> = {
  qualified: 2,
}

export function getSaleStepIndex(state: string, paymentPath: SalePaymentPath = 'partial'): number {
  if (state === 'cancelled') return -1
  const path = workflowStepsForPath(paymentPath)
  const index = path.indexOf(state)
  if (index >= 0) return index
  const legacyIndex = MAIN_PATH.indexOf(state as SaleWorkflowState)
  if (legacyIndex >= 0) return legacyIndex
  return LEGACY_STATE_INDEX[state] ?? 0
}

export function formatSaleState(state: string): string {
  return SALE_WORKFLOW_STATE_LABELS[state as SaleWorkflowState] ?? state
}

export function isDownPayment(installmentNumber: number | null | undefined): boolean {
  return installmentNumber === null || installmentNumber === undefined || installmentNumber === 0
}

export function paymentLabel(installmentNumber: number | null | undefined): string {
  if (isDownPayment(installmentNumber)) return 'Entrada'
  return `Prestação ${installmentNumber}`
}

const PAYMENT_STATUS_LABELS: Record<string, string> = {
  pending: 'Pendente',
  partial: 'Parcial',
  overdue: 'Vencida',
  renegotiated: 'Renegociada',
  paid: 'Liquidada',
  cancelled: 'Cancelada',
  refunded: 'Estornada',
}

export function paymentStatusLabel(status: string): string {
  return PAYMENT_STATUS_LABELS[status] ?? status
}

function paymentAmountOwed(payment: {
  amount_due: string
  amount_paid: string
  current_balance?: string
  penalty_amount?: string
  accrued_interest?: string
  discount_amount?: string
}): number {
  if (payment.current_balance != null) return Number(payment.current_balance)
  const due = Number(payment.amount_due)
  const paid = Number(payment.amount_paid)
  const penalty = Number(payment.penalty_amount ?? 0)
  const interest = Number(payment.accrued_interest ?? 0)
  const discount = Number(payment.discount_amount ?? 0)
  return Math.max(due + penalty + interest - discount - paid, 0)
}

export function formatPaymentOwed(payment: Parameters<typeof paymentAmountOwed>[0]): string {
  return formatMoney(paymentAmountOwed(payment))
}

export function stepTone(
  index: number,
  currentIndex: number,
  cancelled: boolean,
): 'done' | 'current' | 'pending' | 'cancelled' {
  if (cancelled) return 'cancelled'
  if (index < currentIndex) return 'done'
  if (index === currentIndex) return 'current'
  return 'pending'
}

export const stepToneClass: Record<ReturnType<typeof stepTone>, string> = {
  done: 'bg-primary text-primary-foreground',
  current: 'bg-primary/80 text-primary-foreground ring-2 ring-primary ring-offset-2',
  pending: 'bg-muted text-muted-foreground',
  cancelled: 'bg-destructive/15 text-destructive',
}

export function compactSteps(paymentPath: SalePaymentPath = 'partial') {
  return workflowStepsForPath(paymentPath).map((state) => ({
    state,
    label: SALE_WORKFLOW_STATE_LABELS[state as SaleWorkflowState] ?? state,
  }))
}

export function progressPercent(state: string, paymentPath: SalePaymentPath = 'partial'): number {
  const index = getSaleStepIndex(state, paymentPath)
  if (index < 0) return 0
  return Math.round(((index + 1) / workflowStepsForPath(paymentPath).length) * 100)
}

export function formatMoney(value: string | number | null | undefined): string {
  return formatMetical(value)
}

export { cn }
