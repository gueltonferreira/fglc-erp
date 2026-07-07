import { useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { Plus } from 'lucide-react'
import { PageHeader } from '@/components/common/PageHeader'
import { LeadDetailSheet } from '@/components/crm/LeadDetailSheet'
import { PipelineBoard } from '@/components/crm/PipelineBoard'
import { Can } from '@/components/auth/Can'
import { Button } from '@/components/ui/button'
import { Skeleton } from '@/components/ui/skeleton'
import { leadService } from '@/services/crm'
import type { Lead } from '@/types/crm'
import { PERMISSIONS } from '@/types/auth'
import { useNavigate } from 'react-router-dom'

export function PipelinePage() {
  const navigate = useNavigate()
  const [selectedLead, setSelectedLead] = useState<Lead | null>(null)

  const { data, isLoading } = useQuery({
    queryKey: ['crm', 'pipeline'],
    queryFn: () => leadService.getPipeline(),
  })

  return (
    <div className="space-y-6">
      <PageHeader
        title="Pipeline Comercial"
        description="Funil visual de vendas — arraste os leads entre colunas."
        actions={
          <Can permission={PERMISSIONS.LEADS_CREATE}>
            <Button size="sm" onClick={() => navigate('/crm/leads')}>
              <Plus className="h-4 w-4" />
              Novo lead
            </Button>
          </Can>
        }
      />

      {isLoading ? (
        <div className="flex gap-4">
          {Array.from({ length: 5 }).map((_, i) => (
            <Skeleton key={i} className="h-96 w-72 shrink-0 rounded-xl" />
          ))}
        </div>
      ) : (
        <PipelineBoard
          columns={data?.columns ?? []}
          onLeadClick={setSelectedLead}
          canUpdate
        />
      )}

      <LeadDetailSheet
        lead={selectedLead}
        open={!!selectedLead}
        onOpenChange={(o) => !o && setSelectedLead(null)}
      />
    </div>
  )
}
