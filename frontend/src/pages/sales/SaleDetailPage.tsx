import { DealWorkflowHub } from '@/components/workflow/DealWorkflowHub'
import { useParams } from 'react-router-dom'

export function SaleDetailPage() {
  const { id } = useParams<{ id: string }>()
  if (!id) return <p className="text-sm text-destructive">Negócio não encontrado.</p>
  return <DealWorkflowHub workflowId={id} />
}
