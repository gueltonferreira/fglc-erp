import { useMemo } from 'react'
import { useQueryClient } from '@tanstack/react-query'
import {
  advanceWorkflow,
  fetchWorkflowSnapshot,
  invalidateWorkflowRelatedQueries,
  syncWorkflowSnapshot,
} from '@/services/workflow-orchestrator'

export function useWorkflowOrchestrator(workflowId: string) {
  const queryClient = useQueryClient()

  return useMemo(
    () => ({
      fetchSnapshot: () => fetchWorkflowSnapshot(queryClient, workflowId),
      syncSnapshot: () => syncWorkflowSnapshot(queryClient, workflowId),
      invalidateRelated: () => invalidateWorkflowRelatedQueries(queryClient, workflowId),
      advance: (payload: Parameters<typeof advanceWorkflow>[2]) =>
        advanceWorkflow(queryClient, workflowId, payload),
    }),
    [queryClient, workflowId],
  )
}
