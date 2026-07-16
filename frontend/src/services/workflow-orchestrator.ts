import type { QueryClient } from '@tanstack/react-query'
import {
  canAdvanceWorkflow,
  type AdvanceDecision,
  type WorkflowSnapshot,
} from '@/lib/workflow-guards'
import { salesService } from '@/services/sales'
import { workflowService } from '@/services/workflow'
import type { WorkflowAdvanceRequest, WorkflowAdvanceResult } from '@/types/workflow'

export const saleQueryKey = (workflowId: string) => ['sales', workflowId] as const
export const workflowCommandQueryKey = (workflowId: string) =>
  ['workflow', 'command', workflowId] as const

export class WorkflowAdvanceBlockedError extends Error {
  readonly decision: AdvanceDecision

  constructor(decision: AdvanceDecision) {
    super(decision.message ?? 'Avanço bloqueado pelo workflow')
    this.name = 'WorkflowAdvanceBlockedError'
    this.decision = decision
  }
}

const inFlightAdvances = new Map<string, Promise<WorkflowAdvanceResult>>()

export async function fetchWorkflowSnapshot(
  queryClient: QueryClient,
  workflowId: string,
): Promise<WorkflowSnapshot> {
  const [sale, command] = await Promise.all([
    queryClient.fetchQuery({
      queryKey: saleQueryKey(workflowId),
      queryFn: () => salesService.get(workflowId),
    }),
    queryClient.fetchQuery({
      queryKey: workflowCommandQueryKey(workflowId),
      queryFn: () => workflowService.getCommand(workflowId),
    }),
  ])

  return { sale, command }
}

export async function syncWorkflowSnapshot(
  queryClient: QueryClient,
  workflowId: string,
): Promise<WorkflowSnapshot> {
  await Promise.all([
    queryClient.invalidateQueries({ queryKey: saleQueryKey(workflowId) }),
    queryClient.invalidateQueries({ queryKey: workflowCommandQueryKey(workflowId) }),
  ])
  return fetchWorkflowSnapshot(queryClient, workflowId)
}

export async function invalidateWorkflowRelatedQueries(
  queryClient: QueryClient,
  workflowId: string,
): Promise<WorkflowSnapshot> {
  await Promise.all([
    queryClient.invalidateQueries({ queryKey: ['reservations'] }),
    queryClient.invalidateQueries({ queryKey: ['lots'] }),
    queryClient.invalidateQueries({ queryKey: ['crm'] }),
    queryClient.invalidateQueries({ queryKey: ['finance'] }),
    queryClient.invalidateQueries({ queryKey: ['documentation'] }),
    queryClient.invalidateQueries({ queryKey: ['gis'] }),
    queryClient.invalidateQueries({ queryKey: ['contracts'] }),
    queryClient.invalidateQueries({ queryKey: ['dashboard'] }),
    queryClient.invalidateQueries({ queryKey: ['receipts'] }),
  ])
  return syncWorkflowSnapshot(queryClient, workflowId)
}

async function executeAdvance(
  queryClient: QueryClient,
  workflowId: string,
  payload: Omit<WorkflowAdvanceRequest, 'expected_state'>,
): Promise<WorkflowAdvanceResult> {
  const snapshot = await syncWorkflowSnapshot(queryClient, workflowId)
  const decision = canAdvanceWorkflow(snapshot, payload)
  if (!decision.allowed) {
    throw new WorkflowAdvanceBlockedError(decision)
  }

  const result = await workflowService.advance(workflowId, {
    ...payload,
    expected_state: snapshot.sale.workflow.current_state,
  })

  await invalidateWorkflowRelatedQueries(queryClient, workflowId)
  return result
}

/**
 * Único ponto de entrada para avançar o workflow comercial.
 * Garante: snapshot fresco → validação → advance → refetch completo.
 */
export function advanceWorkflow(
  queryClient: QueryClient,
  workflowId: string,
  payload: Omit<WorkflowAdvanceRequest, 'expected_state'>,
): Promise<WorkflowAdvanceResult> {
  const existing = inFlightAdvances.get(workflowId)
  if (existing) {
    return existing.then(() =>
      Promise.reject(
        new WorkflowAdvanceBlockedError({
          allowed: false,
          reason: 'advance_in_progress',
          message: 'Já existe um avanço em curso. Aguarde a conclusão.',
        }),
      ),
    )
  }

  const operation = executeAdvance(queryClient, workflowId, payload).finally(() => {
    inFlightAdvances.delete(workflowId)
  })

  inFlightAdvances.set(workflowId, operation)
  return operation
}

/** Expõe estado interno apenas para testes de regressão. */
export function __resetWorkflowOrchestratorForTests(): void {
  inFlightAdvances.clear()
}
