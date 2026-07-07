import { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Link, useParams } from 'react-router-dom'
import { ArrowLeft } from 'lucide-react'
import { PageHeader } from '@/components/common/PageHeader'
import { ContractStatusBadge } from '@/components/contracts/ContractStatusBadge'
import { SaleFinancialSummary } from '@/components/sales/SaleFinancialSummary'
import { SalePaymentList } from '@/components/sales/SalePaymentList'
import { SalePaymentDialog } from '@/components/sales/SalePaymentDialog'
import { Can } from '@/components/auth/Can'
import { useConfirm } from '@/components/providers/ConfirmProvider'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import {
  Dialog,
  DialogContent,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from '@/components/ui/dialog'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { Textarea } from '@/components/ui/textarea'
import { notify } from '@/lib/notify'
import { formatMoney } from '@/lib/sale-utils'
import { contractService } from '@/services/contracts'
import { salesService } from '@/services/sales'
import { CONTRACT_MODALITY_LABELS } from '@/types/contract'
import type { Payment } from '@/types/sales'
import { PERMISSIONS } from '@/types/auth'

export function ContractDetailPage() {
  const { id } = useParams<{ id: string }>()
  const confirm = useConfirm()
  const queryClient = useQueryClient()
  const [paymentTarget, setPaymentTarget] = useState<Payment | null>(null)
  const [editOpen, setEditOpen] = useState(false)
  const [notes, setNotes] = useState('')
  const [contractDate, setContractDate] = useState('')

  const { data, isLoading, isError } = useQuery({
    queryKey: ['contracts', id],
    queryFn: () => contractService.get(id!),
    enabled: !!id,
  })

  const invalidate = () => {
    queryClient.invalidateQueries({ queryKey: ['contracts'] })
    queryClient.invalidateQueries({ queryKey: ['sales'] })
  }

  const statusMutation = useMutation({
    mutationFn: (action: 'sign' | 'activate' | 'complete' | 'cancel') => {
      if (!id) throw new Error('missing id')
      if (action === 'sign') return contractService.sign(id)
      if (action === 'activate') return contractService.activate(id)
      if (action === 'complete') return contractService.complete(id)
      return contractService.cancel(id)
    },
    onSuccess: () => {
      invalidate()
      notify.success('Estado do contrato actualizado')
    },
    onError: (err: { response?: { data?: { detail?: string } } }) => {
      notify.error(err.response?.data?.detail ?? 'Não foi possível actualizar o contrato')
    },
  })

  const updateMutation = useMutation({
    mutationFn: () =>
      contractService.update(id!, {
        notes: notes || null,
        contract_date: contractDate || null,
      }),
    onSuccess: () => {
      invalidate()
      notify.success('Contrato actualizado')
      setEditOpen(false)
    },
    onError: () => notify.error('Não foi possível actualizar o contrato'),
  })

  const payMutation = useMutation({
    mutationFn: ({
      paymentId,
      values,
    }: {
      paymentId: string
      values: Parameters<typeof salesService.registerPayment>[2]
    }) => salesService.registerPayment(id!, paymentId, values),
    onSuccess: () => {
      invalidate()
      notify.success('Pagamento registado')
      setPaymentTarget(null)
    },
    onError: (err: { response?: { data?: { detail?: string } } }) => {
      notify.error(err.response?.data?.detail ?? 'Não foi possível registar o pagamento')
    },
  })

  if (isLoading) {
    return <p className="text-sm text-muted-foreground">A carregar contrato…</p>
  }

  if (isError || !data) {
    return (
      <div className="space-y-4">
        <Button variant="ghost" asChild>
          <Link to="/contracts">
            <ArrowLeft className="mr-2 h-4 w-4" />
            Voltar
          </Link>
        </Button>
        <p className="text-sm text-destructive">Contrato não encontrado.</p>
      </div>
    )
  }

  const canEdit = data.status !== 'cancelled' && data.status !== 'paid_off'

  return (
    <div className="space-y-6">
      <div className="flex items-center gap-2">
        <Button variant="ghost" size="sm" asChild>
          <Link to="/contracts">
            <ArrowLeft className="mr-2 h-4 w-4" />
            Contratos
          </Link>
        </Button>
      </div>

      <PageHeader
        title={data.contract_number}
        description={`${data.client_name ?? 'Cliente'} · Lote ${data.lot_number ?? '—'}${
          data.development_name ? ` · ${data.development_name}` : ''
        }`}
        actions={
          <div className="flex flex-wrap gap-2">
            {data.workflow_instance_id && (
              <Button variant="outline" asChild>
                <Link to={`/sales/${data.workflow_instance_id}`}>
                  Ver negócio {data.workflow_reference_number}
                </Link>
              </Button>
            )}
            <Can permission={PERMISSIONS.CONTRACTS_UPDATE}>
              {canEdit && (
                <Button
                  variant="outline"
                  onClick={() => {
                    setNotes(data.notes ?? '')
                    setContractDate(data.contract_date)
                    setEditOpen(true)
                  }}
                >
                  Editar
                </Button>
              )}
            </Can>
          </div>
        }
      />

      <div className="grid gap-4 md:grid-cols-2">
        <Card>
          <CardHeader>
            <CardTitle className="text-base">Dados do contrato</CardTitle>
          </CardHeader>
          <CardContent className="space-y-3 text-sm">
            <div className="flex items-center justify-between">
              <span className="text-muted-foreground">Estado</span>
              <ContractStatusBadge status={data.status} />
            </div>
            <div className="flex items-center justify-between">
              <span className="text-muted-foreground">Modalidade</span>
              <Badge variant="outline">
                {CONTRACT_MODALITY_LABELS[data.sale_modality] ?? data.sale_modality}
              </Badge>
            </div>
            <div className="flex justify-between">
              <span className="text-muted-foreground">Data</span>
              <span>{new Date(data.contract_date).toLocaleDateString('pt-PT')}</span>
            </div>
            <div className="flex justify-between">
              <span className="text-muted-foreground">Valor total</span>
              <span className="font-medium">{formatMoney(data.total_amount)}</span>
            </div>
            <div className="flex justify-between">
              <span className="text-muted-foreground">Entrada</span>
              <span>{formatMoney(data.down_payment)}</span>
            </div>
            <div className="flex justify-between">
              <span className="text-muted-foreground">Prestações</span>
              <span>{data.installment_count}</span>
            </div>
            {data.seller_name && (
              <div className="flex justify-between">
                <span className="text-muted-foreground">Vendedor</span>
                <span>{data.seller_name}</span>
              </div>
            )}
            {data.notes && (
              <div>
                <p className="text-muted-foreground">Observações</p>
                <p className="mt-1 whitespace-pre-wrap">{data.notes}</p>
              </div>
            )}
          </CardContent>
        </Card>

        <SaleFinancialSummary summary={data.summary} />
      </div>

      <Card>
        <CardHeader className="flex flex-row items-center justify-between">
          <CardTitle className="text-base">Acções</CardTitle>
        </CardHeader>
        <CardContent className="flex flex-wrap gap-2">
          <Can permission={PERMISSIONS.CONTRACTS_UPDATE}>
            {data.status === 'draft' && (
              <Button
                variant="outline"
                loading={statusMutation.isPending}
                onClick={() => statusMutation.mutate('sign')}
              >
                Assinar
              </Button>
            )}
            {(data.status === 'draft' || data.status === 'signed') && (
              <Button
                variant="outline"
                loading={statusMutation.isPending}
                onClick={() => statusMutation.mutate('activate')}
              >
                Activar
              </Button>
            )}
            {(data.status === 'active' || data.status === 'signed') && (
              <Button
                loading={statusMutation.isPending}
                onClick={() => statusMutation.mutate('complete')}
              >
                Marcar concluído
              </Button>
            )}
          </Can>
          <Can permission={PERMISSIONS.CONTRACTS_CANCEL}>
            {data.status !== 'cancelled' && data.status !== 'paid_off' && (
              <Button
                variant="destructive"
                loading={statusMutation.isPending}
                onClick={() => {
                  void confirm({
                    title: 'Cancelar contrato',
                    description: `Cancelar ${data.contract_number}?`,
                    confirmLabel: 'Cancelar contrato',
                  }).then((ok) => {
                    if (ok) statusMutation.mutate('cancel')
                  })
                }}
              >
                Cancelar
              </Button>
            )}
          </Can>
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle className="text-base">Plano de pagamentos</CardTitle>
        </CardHeader>
        <CardContent>
          <SalePaymentList
            payments={data.payments}
            onPay={(payment) => setPaymentTarget(payment)}
          />
        </CardContent>
      </Card>

      <Dialog open={editOpen} onOpenChange={setEditOpen}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>Editar contrato</DialogTitle>
          </DialogHeader>
          <div className="space-y-4">
            <div className="space-y-2">
              <Label htmlFor="contract-date">Data do contrato</Label>
              <Input
                id="contract-date"
                type="date"
                value={contractDate}
                onChange={(e) => setContractDate(e.target.value)}
              />
            </div>
            <div className="space-y-2">
              <Label htmlFor="notes">Observações</Label>
              <Textarea
                id="notes"
                rows={3}
                value={notes}
                onChange={(e) => setNotes(e.target.value)}
              />
            </div>
          </div>
          <DialogFooter>
            <Button variant="outline" onClick={() => setEditOpen(false)}>
              Cancelar
            </Button>
            <Button loading={updateMutation.isPending} onClick={() => updateMutation.mutate()}>
              Guardar
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>

      {paymentTarget && (
        <SalePaymentDialog
          payment={paymentTarget}
          open={!!paymentTarget}
          onOpenChange={(open) => !open && setPaymentTarget(null)}
          loading={payMutation.isPending}
          onSubmit={(values) =>
            payMutation.mutate({ paymentId: paymentTarget.id, values })
          }
        />
      )}
    </div>
  )
}
