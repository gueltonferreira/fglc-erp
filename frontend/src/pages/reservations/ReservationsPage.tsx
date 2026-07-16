import { useMemo, useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useNavigate } from 'react-router-dom'
import { DataTable, type DataTableColumn } from '@/components/common/DataTable'
import { PageHeader } from '@/components/common/PageHeader'
import { SearchInput } from '@/components/crud/SearchInput'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Can } from '@/components/auth/Can'
import { useConfirm } from '@/components/providers/ConfirmProvider'
import { notify } from '@/lib/notify'
import { invalidateGisMapQueries } from '@/modules/gis/hooks/useDevelopmentMap'
import { reservationService } from '@/services/reservations'
import type { Reservation } from '@/types/reservation'
import { PERMISSIONS } from '@/types/auth'

const STATUS_LABELS: Record<string, string> = {
  active: 'Activa',
  cancelled: 'Cancelada',
  converted: 'Convertida',
  expired: 'Expirada',
}

export function ReservationsPage() {
  const navigate = useNavigate()
  const confirm = useConfirm()
  const queryClient = useQueryClient()
  const [search, setSearch] = useState('')

  const { data, isLoading } = useQuery({
    queryKey: ['reservations', search],
    queryFn: () => reservationService.list({ limit: 100 }),
  })

  const cancelMutation = useMutation({
    mutationFn: (id: string) => reservationService.cancel(id),
    onSuccess: () => {
      notify.success('Reserva cancelada')
      void queryClient.invalidateQueries({ queryKey: ['reservations'] })
      void queryClient.invalidateQueries({ queryKey: ['lots'] })
      invalidateGisMapQueries(queryClient)
    },
    onError: () => notify.error('Não foi possível cancelar a reserva'),
  })

  const filtered = useMemo(() => {
    const items = data?.items ?? []
    if (!search.trim()) return items
    const term = search.toLowerCase()
    return items.filter(
      (r) =>
        r.reservation_number.toLowerCase().includes(term) ||
        r.client_name?.toLowerCase().includes(term) ||
        r.lot_number?.toLowerCase().includes(term)
    )
  }, [data?.items, search])

  const columns = useMemo<DataTableColumn<Reservation>[]>(
    () => [
      {
        key: 'number',
        header: 'Reserva',
        cell: (row) => (
          <div>
            <p className="font-medium">{row.reservation_number}</p>
            <p className="text-xs text-muted-foreground">{row.development_name ?? '—'}</p>
          </div>
        ),
      },
      {
        key: 'client',
        header: 'Cliente / Lote',
        cell: (row) => (
          <div>
            <p>{row.client_name ?? '—'}</p>
            <p className="text-xs text-muted-foreground">Lote {row.lot_number ?? '—'}</p>
          </div>
        ),
      },
      {
        key: 'status',
        header: 'Estado',
        cell: (row) => (
          <Badge variant={row.status === 'active' ? 'default' : 'secondary'}>
            {STATUS_LABELS[row.status] ?? row.status}
          </Badge>
        ),
      },
      {
        key: 'actions',
        header: '',
        cell: (row) =>
          row.status === 'active' ? (
            <Can permission={PERMISSIONS.RESERVATIONS_CANCEL}>
              <Button
                size="sm"
                variant="outline"
                onClick={(e) => {
                  e.stopPropagation()
                  void confirm({
                    title: 'Cancelar reserva',
                    description: `Cancelar ${row.reservation_number}?`,
                    confirmLabel: 'Cancelar reserva',
                  }).then((ok) => {
                    if (ok) cancelMutation.mutate(row.id)
                  })
                }}
              >
                Cancelar
              </Button>
            </Can>
          ) : null,
      },
    ],
    [cancelMutation, confirm]
  )

  return (
    <div className="space-y-6">
      <PageHeader
        title="Reservas de Lote"
        description="Gestão de reservas comerciais — bloqueio de lote até contrato ou cancelamento."
        actions={
          <Can permission={PERMISSIONS.RESERVATIONS_CREATE}>
            <Button onClick={() => navigate('/sales')}>Nova via Negócio</Button>
          </Can>
        }
      />

      <SearchInput
        value={search}
        onChange={setSearch}
        placeholder="Pesquisar por número, cliente ou lote…"
      />

      <DataTable
        columns={columns}
        data={filtered}
        loading={isLoading}
        getRowId={(row) => row.id}
        emptyTitle="Nenhuma reserva encontrada."
        onRowClick={(row) => {
          if (row.workflow_instance_id) navigate(`/sales/${row.workflow_instance_id}`)
        }}
      />
    </div>
  )
}
