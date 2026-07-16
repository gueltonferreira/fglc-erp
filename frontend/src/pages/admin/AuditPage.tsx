import { useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { DataTable, type DataTableColumn } from '@/components/common/DataTable'
import { PageHeader } from '@/components/common/PageHeader'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { formatDateTime } from '@/lib/locale'
import { auditService, type AuditLog } from '@/services/audit'

export function AuditPage() {
  const [action, setAction] = useState('')
  const [entityName, setEntityName] = useState('')

  const { data, isLoading } = useQuery({
    queryKey: ['audit', action, entityName],
    queryFn: () =>
      auditService.list({
        limit: 100,
        action: action || undefined,
        entity_name: entityName || undefined,
      }),
  })

  const columns: DataTableColumn<AuditLog>[] = [
    {
      key: 'when',
      header: 'Data',
      cell: (row) => formatDateTime(row.created_at),
    },
    {
      key: 'who',
      header: 'Utilizador',
      cell: (row) => row.user_name ?? row.user_id ?? '—',
    },
    {
      key: 'action',
      header: 'Acção',
      cell: (row) => row.action,
    },
    {
      key: 'entity',
      header: 'Entidade',
      cell: (row) => (
        <div>
          <p className="font-medium">{row.entity_name}</p>
          {row.entity_id && <p className="text-xs text-muted-foreground">{row.entity_id}</p>}
        </div>
      ),
    },
  ]

  return (
    <div className="space-y-6">
      <PageHeader
        title="Auditoria"
        description="Registo de acções críticas no sistema."
      />

      <div className="grid gap-4 sm:grid-cols-2">
        <div className="space-y-2">
          <Label htmlFor="audit-action">Acção</Label>
          <Input
            id="audit-action"
            value={action}
            onChange={(e) => setAction(e.target.value)}
            placeholder="Ex.: post_sale_service.payment"
          />
        </div>
        <div className="space-y-2">
          <Label htmlFor="audit-entity">Entidade</Label>
          <Input
            id="audit-entity"
            value={entityName}
            onChange={(e) => setEntityName(e.target.value)}
            placeholder="Ex.: contract, lot, user"
          />
        </div>
      </div>

      <DataTable
        columns={columns}
        data={data?.items ?? []}
        loading={isLoading}
        getRowId={(row) => row.id}
        emptyTitle="Nenhum registo de auditoria encontrado."
      />
    </div>
  )
}
