import { SALE_WORKFLOW_STATE_LABELS, type SaleWorkflowState } from '@/types/workflow'
import { cn } from '@/lib/utils'

const MAIN_PATH: SaleWorkflowState[] = [
  'lead',
  'qualified',
  'visit_scheduled',
  'reservation',
  'entrada_recebida',
  'contract_signed',
  'in_payment',
  'paid_off',
  'lot_delivered',
  'duat_issued',
  'completed',
]

export function getSaleStepIndex(state: string): number {
  if (state === 'cancelled') return -1
  const index = MAIN_PATH.indexOf(state as SaleWorkflowState)
  return index >= 0 ? index : 0
}

export function formatSaleState(state: string): string {
  return SALE_WORKFLOW_STATE_LABELS[state as SaleWorkflowState] ?? state
}

export function paymentLabel(installmentNumber: number | null): string {
  if (installmentNumber === 0) return 'Entrada'
  if (installmentNumber === null) return 'Pagamento'
  return `Prestação ${installmentNumber}`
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

export function canCreateContract(state: string): boolean {
  return ['reservation', 'entrada_recebida'].includes(state)
}

export function compactSteps() {
  return MAIN_PATH.map((state) => ({
    state,
    label: SALE_WORKFLOW_STATE_LABELS[state],
  }))
}

export function progressPercent(state: string): number {
  const index = getSaleStepIndex(state)
  if (index < 0) return 0
  return Math.round(((index + 1) / MAIN_PATH.length) * 100)
}

export function formatMoney(value: string | number | null | undefined): string {
  if (value === null || value === undefined || value === '') return '—'
  const num = typeof value === 'string' ? Number(value) : value
  if (Number.isNaN(num)) return '—'
  return new Intl.NumberFormat('pt-PT', {
    style: 'currency',
    currency: 'AOA',
    maximumFractionDigits: 0,
  }).format(num)
}

export { cn }
