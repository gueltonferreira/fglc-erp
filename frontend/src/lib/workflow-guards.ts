/**
 * Invariantes do workflow comercial (frontend).
 *
 * Causa raiz da regressão Reserva → Receber Entrada:
 * - `command.can_advance=true` não implica que a entrada esteja paga.
 * - O componente chamava `advance()` directamente com cache React Query potencialmente stale.
 * - `invalidateQueries` era fire-and-forget (sem await/refetch).
 * - Lógica de decisão duplicada entre botão, mutations e formulários.
 *
 * Regra: todo avanço passa por `canAdvanceWorkflow()` + `advanceWorkflow()`.
 */
import { isDownPayment } from '@/lib/sale-utils'
import {
  isFullCashPath,
  resolvePaymentPath,
} from '@/lib/workflow-path'
import type { Contract, Payment, SaleDetail } from '@/types/sales'
import type { WorkflowAdvanceRequest, WorkflowCommand } from '@/types/workflow'

const LOT_ASSOCIATION_BLOCKER = 'Associe um lote antes de reservar'

export interface WorkflowSnapshot {
  sale: SaleDetail
  command: WorkflowCommand
}

export type AdvanceBlockReason =
  | 'workflow_not_synchronized'
  | 'terminal_state'
  | 'command_blocked'
  | 'advance_in_progress'
  | 'reservation_contract_missing'
  | 'reservation_down_payment_unpaid'
  | 'reservation_pending_down_payment_missing'
  | 'lot_association_required'

export type WorkflowPrimaryActionType =
  | 'none'
  | 'advance'
  | 'open_contract_form'
  | 'create_finance_handoff'
  | 'wait_cashier'
  | 'open_documentation'
  | 'link_lot'
  | 'blocked'
  | 'sync_required'

export interface AdvanceDecision {
  allowed: boolean
  reason?: AdvanceBlockReason
  message?: string
}

export interface PrimaryWorkflowAction {
  type: WorkflowPrimaryActionType
  payment?: Payment
  decision?: AdvanceDecision
  message?: string
}

/** Lote persistido no workflow ou selecção local ainda não reflectida no /command. */
export function resolveLinkedLotId(
  persistedLotId: string | null | undefined,
  selectedLotId: string | undefined,
): string | undefined {
  return persistedLotId ?? selectedLotId
}

/** Bloqueadores visíveis — omite associação de lote quando já há lote ligado ou em curso. */
export function filterLotBlockers(
  blockers: string[],
  linkedLotId: string | undefined,
  linkingLot: boolean,
): string[] {
  if (!linkedLotId && !linkingLot) return blockers
  return blockers.filter((blocker) => blocker !== LOT_ASSOCIATION_BLOCKER)
}

/** Prestação pendente — entrada no fluxo parcial ou pagamento integral no fluxo total. */
export function findPendingPayment(contract: Contract): Payment | undefined {
  return contract.payments.find((payment) => payment.status !== 'paid')
}

export function findPendingDownPayment(contract: Contract): Payment | undefined {
  return contract.payments.find(
    (payment) => isDownPayment(payment.installment_number) && payment.status !== 'paid',
  )
}

export function isFinanciallyReadyAtReservation(snapshot: WorkflowSnapshot): boolean {
  const path = resolvePaymentPath(snapshot.sale.workflow, snapshot.sale.contract)
  if (isFullCashPath(path)) {
    return snapshot.sale.summary?.is_fully_paid === true
  }
  return snapshot.sale.summary?.down_payment_paid === true
}

export function isWorkflowSynchronized(snapshot: WorkflowSnapshot): boolean {
  return snapshot.sale.workflow.current_state === snapshot.command.current_state
}

export function isDownPaymentPaid(snapshot: WorkflowSnapshot): boolean {
  return snapshot.sale.summary?.down_payment_paid === true
}

function evaluateReservationAdvance(
  snapshot: WorkflowSnapshot,
  payload: Partial<WorkflowAdvanceRequest>,
): AdvanceDecision {
  const { sale } = snapshot
  const paymentPath = resolvePaymentPath(sale.workflow, sale.contract)
  const contract = sale.contract
  const ready = isFinanciallyReadyAtReservation(snapshot)

  // Sales must never register payments — only Finance Task / Caixa.
  if (payload.payment) {
    return {
      allowed: false,
      reason: 'reservation_down_payment_unpaid',
      message:
        'O pagamento da entrada é feito pelo Caixa via tarefa financeira. Gere o código e entregue ao Caixa.',
    }
  }

  if (!contract && !payload.contract) {
    return {
      allowed: false,
      reason: 'reservation_contract_missing',
      message: 'Defina as condições do contrato e gere o código para o Caixa',
    }
  }

  if (!ready) {
    return {
      allowed: false,
      reason: 'reservation_down_payment_unpaid',
      message: isFullCashPath(paymentPath)
        ? 'Aguarde a confirmação do Caixa (quitação) antes de avançar'
        : 'Aguarde a confirmação do Caixa (entrada) antes de avançar',
    }
  }

  return { allowed: true }
}

/**
 * Invariante única do frontend: nenhum avanço pode ocorrer sem cumprir
 * sincronização e pré-condições financeiras do estado actual.
 */
export function canAdvanceWorkflow(
  snapshot: WorkflowSnapshot,
  payload: Partial<WorkflowAdvanceRequest> = {},
): AdvanceDecision {
  const { sale, command } = snapshot
  const state = sale.workflow.current_state

  if (!isWorkflowSynchronized(snapshot)) {
    return {
      allowed: false,
      reason: 'workflow_not_synchronized',
      message: 'O negócio ainda não está sincronizado. Aguarde a actualização dos dados.',
    }
  }

  if (state === 'completed' || state === 'cancelled') {
    return {
      allowed: false,
      reason: 'terminal_state',
      message: 'Negócio em estado terminal',
    }
  }

  if (
    state === 'reservation' &&
    (command.requires_payload === 'contract_payment' ||
      command.requires_payload === 'contract_handoff' ||
      command.requires_payload === 'finance_handoff')
  ) {
    return evaluateReservationAdvance(snapshot, payload)
  }

  if (command.requires_payload === 'lot' && !sale.workflow.lot_id && !payload.lot_id) {
    return {
      allowed: false,
      reason: 'lot_association_required',
      message: LOT_ASSOCIATION_BLOCKER,
    }
  }

  const visibleBlockers = filterLotBlockers(command.blockers, sale.workflow.lot_id ?? undefined, false)
  if (!command.can_advance && visibleBlockers.length > 0) {
    return {
      allowed: false,
      reason: 'command_blocked',
      message: visibleBlockers[0],
    }
  }

  return { allowed: true }
}

/** Decide o que o botão primário deve fazer — nunca chama advance directamente. */
export function resolvePrimaryWorkflowAction(snapshot: WorkflowSnapshot): PrimaryWorkflowAction {
  const { sale, command } = snapshot
  const state = sale.workflow.current_state

  if (state === 'completed' || state === 'cancelled') {
    return { type: 'none' }
  }

  if (!isWorkflowSynchronized(snapshot)) {
    return {
      type: 'sync_required',
      message: 'A sincronizar dados do negócio…',
    }
  }

  if (state === 'lot_delivered') {
    return { type: 'open_documentation' }
  }

  if (state === 'reservation') {
    if (command.finance_task && command.finance_task.status === 'pending') {
      return { type: 'wait_cashier' }
    }
    if (!sale.contract) {
      return { type: 'open_contract_form' }
    }
    // Entrada / quitação: Finance Task handoff only — never Sales payment form.
    if (
      command.requires_payload === 'finance_handoff' ||
      command.requires_payload === 'contract_handoff' ||
      command.requires_payload === 'contract_payment'
    ) {
      if (!isFinanciallyReadyAtReservation(snapshot)) {
        return { type: 'create_finance_handoff' }
      }
      const decision = canAdvanceWorkflow(snapshot, {})
      if (!decision.allowed) {
        return { type: 'blocked', decision }
      }
      return { type: 'advance' }
    }
  }

  if (command.requires_payload === 'lot' && !sale.workflow.lot_id) {
    return { type: 'link_lot' }
  }

  const decision = canAdvanceWorkflow(snapshot, {})
  if (!decision.allowed) {
    return { type: 'blocked', decision }
  }

  return { type: 'advance' }
}

export function isPrimaryActionDisabled(
  action: PrimaryWorkflowAction,
  options: { pending?: boolean; blockers?: string[] },
): boolean {
  if (options.pending) return true
  if (action.type === 'blocked') return true
  if (action.type === 'sync_required') return true
  if (action.type === 'none') return true
  if (options.blockers?.length) return true
  return false
}
