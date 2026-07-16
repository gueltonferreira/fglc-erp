import { useMemo, useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useNavigate } from 'react-router-dom'
import { Plus } from 'lucide-react'
import { DataTable, type DataTableColumn } from '@/components/common/DataTable'
import { PageHeader } from '@/components/common/PageHeader'
import { SearchInput } from '@/components/crud/SearchInput'
import { ContractStatusBadge } from '@/components/contracts/ContractStatusBadge'
import { SaleContractForm } from '@/components/sales/SaleContractForm'
import { Can } from '@/components/auth/Can'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import {
  Dialog,
  DialogContent,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from '@/components/ui/dialog'
import { Label } from '@/components/ui/label'
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from '@/components/ui/select'
import { notify } from '@/lib/notify'
import { formatDate } from '@/lib/locale'
import { formatMoney } from '@/lib/sale-utils'
import { invalidateGisMapQueries } from '@/modules/gis/hooks/useDevelopmentMap'
import { contractService } from '@/services/contracts'
import { reservationService } from '@/services/reservations'
import { salesService } from '@/services/sales'
import { lotService } from '@/services/resources'
import {
  CONTRACT_MODALITY_LABELS,
  CONTRACT_STATUS_LABELS,
  type ContractListItem,
  type ContractStatus,
} from '@/types/contract'
import type { ContractCreatePayload } from '@/types/sales'
import { PERMISSIONS } from '@/types/auth'

export function ContractsPage() {
  const navigate = useNavigate()
  const queryClient = useQueryClient()
  const [search, setSearch] = useState('')
  const [statusFilter, setStatusFilter] = useState('')
  const [dialogOpen, setDialogOpen] = useState(false)
  const [sourceType, setSourceType] = useState<'workflow' | 'reservation'>('workflow')
  const [sourceId, setSourceId] = useState('')

  const { data, isLoading } = useQuery({
    queryKey: ['contracts', search, statusFilter],
    queryFn: () =>
      contractService.list({
        search: search || undefined,
        status: statusFilter || undefined,
        limit: 100,
      }),
  })

  const { data: salesData } = useQuery({
    queryKey: ['sales', 'for-contract'],
    queryFn: () => salesService.list({ limit: 100 }),
    enabled: dialogOpen,
  })

  const { data: reservationsData } = useQuery({
    queryKey: ['reservations', 'for-contract'],
    queryFn: () => reservationService.list({ status: 'active', limit: 100 }),
    enabled: dialogOpen,
  })

  const selectedSale = salesData?.items.find((s) => s.id === sourceId)
  const selectedReservation = reservationsData?.items.find((r) => r.id === sourceId)

  const { data: lotData } = useQuery({
    queryKey: ['lots', selectedSale?.lot_id ?? selectedReservation?.lot_id],
    queryFn: () => lotService.get((selectedSale?.lot_id ?? selectedReservation?.lot_id)!),
    enabled: !!(selectedSale?.lot_id ?? selectedReservation?.lot_id),
  })

  const createMutation = useMutation({
    mutationFn: (payload: ContractCreatePayload) => {
      if (sourceType === 'workflow') {
        return contractService.create({ ...payload, workflow_instance_id: sourceId })
      }
      return contractService.create({ ...payload, reservation_id: sourceId })
    },
    onSuccess: (contract) => {
      queryClient.invalidateQueries({ queryKey: ['contracts'] })
      queryClient.invalidateQueries({ queryKey: ['sales'] })
      invalidateGisMapQueries(queryClient)
      notify.success('Contrato criado')
      setDialogOpen(false)
      setSourceId('')
      navigate(`/contracts/${contract.id}`)
    },
    onError: (err: { response?: { data?: { detail?: string } } }) => {
      notify.error(err.response?.data?.detail ?? 'Não foi possível criar o contrato')
    },
  })

  const workflowOptions = useMemo(
    () =>
      (salesData?.items ?? []).filter(
        (s) => !s.contract_id && s.client_id && s.lot_id,
      ),
    [salesData?.items],
  )

  const reservationOptions = useMemo(
    () =>
      (reservationsData?.items ?? []).filter(
        (r) => r.workflow_instance_id && r.status === 'active',
      ),
    [reservationsData?.items],
  )

  const columns = useMemo<DataTableColumn<ContractListItem>[]>(
    () => [
      {
        key: 'number',
        header: 'Contrato',
        cell: (row) => (
          <div>
            <p className="font-medium">{row.contract_number}</p>
            <p className="text-xs text-muted-foreground">
              {row.workflow_reference_number ?? 'Sem negócio'}
            </p>
          </div>
        ),
      },
      {
        key: 'client',
        header: 'Cliente / Lote',
        cell: (row) => (
          <div>
            <p>{row.client_name ?? '—'}</p>
            <p className="text-xs text-muted-foreground">
              Lote {row.lot_number ?? '—'}
              {row.development_name ? ` · ${row.development_name}` : ''}
            </p>
          </div>
        ),
      },
      {
        key: 'status',
        header: 'Estado',
        cell: (row) => <ContractStatusBadge status={row.status} />,
      },
      {
        key: 'modality',
        header: 'Modalidade',
        cell: (row) => (
          <Badge variant="outline">
            {CONTRACT_MODALITY_LABELS[row.sale_modality] ?? row.sale_modality}
          </Badge>
        ),
      },
      {
        key: 'finance',
        header: 'Financeiro',
        cell: (row) => (
          <div className="text-sm">
            <p>{formatMoney(row.total_paid)} / {formatMoney(row.total_amount)}</p>
            <p className="text-xs text-muted-foreground">
              Saldo: {formatMoney(row.balance)}
            </p>
          </div>
        ),
      },
      {
        key: 'date',
        header: 'Data',
        cell: (row) => formatDate(row.contract_date),
      },
    ],
    [],
  )

  return (
    <div className="space-y-6">
      <PageHeader
        title="Contratos"
        description="Gestão de contratos de venda — criação, acompanhamento financeiro e estados."
        actions={
          <Can permission={PERMISSIONS.CONTRACTS_CREATE}>
            <Button onClick={() => setDialogOpen(true)}>
              <Plus className="mr-2 h-4 w-4" />
              Novo contrato
            </Button>
          </Can>
        }
      />

      <div className="flex flex-col gap-3 sm:flex-row sm:items-center">
        <SearchInput
          value={search}
          onChange={setSearch}
          placeholder="Pesquisar por número, cliente ou lote…"
        />
        <Select
          value={statusFilter || '__all__'}
          onValueChange={(v) => setStatusFilter(v === '__all__' ? '' : v)}
        >
          <SelectTrigger className="w-full sm:w-[180px]">
            <SelectValue placeholder="Estado" />
          </SelectTrigger>
          <SelectContent>
            <SelectItem value="__all__">Todos os estados</SelectItem>
            {(Object.keys(CONTRACT_STATUS_LABELS) as ContractStatus[]).map((s) => (
              <SelectItem key={s} value={s}>
                {CONTRACT_STATUS_LABELS[s]}
              </SelectItem>
            ))}
          </SelectContent>
        </Select>
      </div>

      <DataTable
        columns={columns}
        data={data?.items ?? []}
        loading={isLoading}
        getRowId={(row) => row.id}
        emptyTitle="Sem contratos"
        emptyDescription="Crie o primeiro contrato a partir de um negócio ou reserva."
        onRowClick={(row) => navigate(`/contracts/${row.id}`)}
      />

      <Dialog open={dialogOpen} onOpenChange={setDialogOpen}>
        <DialogContent className="max-w-lg">
          <DialogHeader>
            <DialogTitle>Novo contrato</DialogTitle>
          </DialogHeader>

          <div className="space-y-4">
            <div className="space-y-2">
              <Label>Origem</Label>
              <Select
                value={sourceType}
                onValueChange={(v) => {
                  setSourceType(v as 'workflow' | 'reservation')
                  setSourceId('')
                }}
              >
                <SelectTrigger>
                  <SelectValue />
                </SelectTrigger>
                <SelectContent>
                  <SelectItem value="workflow">Negócio</SelectItem>
                  <SelectItem value="reservation">Reserva</SelectItem>
                </SelectContent>
              </Select>
            </div>

            <div className="space-y-2">
              <Label>{sourceType === 'workflow' ? 'Negócio' : 'Reserva'}</Label>
              <Select value={sourceId} onValueChange={setSourceId}>
                <SelectTrigger>
                  <SelectValue placeholder="Seleccionar…" />
                </SelectTrigger>
                <SelectContent>
                  {sourceType === 'workflow'
                    ? workflowOptions.map((s) => (
                        <SelectItem key={s.id} value={s.id}>
                          {s.reference_number} — {s.client_name ?? 'Sem cliente'} / Lote{' '}
                          {s.lot_number ?? '—'}
                        </SelectItem>
                      ))
                    : reservationOptions.map((r) => (
                        <SelectItem key={r.id} value={r.id}>
                          {r.reservation_number} — {r.client_name ?? '—'} / Lote{' '}
                          {r.lot_number ?? '—'}
                        </SelectItem>
                      ))}
                </SelectContent>
              </Select>
            </div>

            {sourceId && (
              <SaleContractForm
                lotPrice={lotData ? Number(lotData.price) : undefined}
                loading={createMutation.isPending}
                onSubmit={(payload) => createMutation.mutate(payload)}
              />
            )}
          </div>

          <DialogFooter />
        </DialogContent>
      </Dialog>
    </div>
  )
}
