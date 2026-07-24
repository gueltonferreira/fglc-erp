import { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Link, useParams } from 'react-router-dom'
import { ArrowLeft } from 'lucide-react'
import { PageHeader } from '@/components/common/PageHeader'
import { PageState } from '@/components/common/PageState'
import { ContractStatusBadge } from '@/components/contracts/ContractStatusBadge'
import { SaleFinancialSummary } from '@/components/sales/SaleFinancialSummary'
import { SalePaymentList } from '@/components/sales/SalePaymentList'
import { SalePaymentDialog } from '@/components/sales/SalePaymentDialog'
import { DealPriceAdminBanner } from '@/components/sales/DealPriceAdminBanner'
import { Can } from '@/components/auth/Can'
import { useConfirm } from '@/components/providers/ConfirmProvider'
import {
  isSignificantDeviationError,
  isSignificantPriceDeviation,
} from '@/lib/deal-price'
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
import { formatDate } from '@/lib/locale'
import { formatMoney } from '@/lib/sale-utils'
import { invalidateGisMapQueries } from '@/modules/gis/hooks/useDevelopmentMap'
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
  const [priceOpen, setPriceOpen] = useState(false)
  const [notes, setNotes] = useState('')
  const [contractDate, setContractDate] = useState('')
  const [priceTotal, setPriceTotal] = useState('')
  const [priceDown, setPriceDown] = useState('')
  const [priceReason, setPriceReason] = useState('')

  const { data, isLoading, isError } = useQuery({
    queryKey: ['contracts', id],
    queryFn: () => contractService.get(id!),
    enabled: !!id,
  })

  const invalidate = () => {
    queryClient.invalidateQueries({ queryKey: ['contracts'] })
    queryClient.invalidateQueries({ queryKey: ['sales'] })
    queryClient.invalidateQueries({ queryKey: ['dashboard'] })
    queryClient.invalidateQueries({ queryKey: ['receipts'] })
    invalidateGisMapQueries(queryClient)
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

  const priceMutation = useMutation({
    mutationFn: (confirmDeviation: boolean) =>
      contractService.changePrice(id!, {
        total_amount: Number(priceTotal),
        down_payment: data?.sale_modality === 'cash' ? Number(priceTotal) : Number(priceDown),
        reason: priceReason,
        confirm_significant_deviation: confirmDeviation,
      }),
    onSuccess: () => {
      invalidate()
      notify.success('Preço do negócio corrigido')
      setPriceOpen(false)
    },
    onError: (err: { response?: { data?: { detail?: string } } }) => {
      notify.error(err.response?.data?.detail ?? 'Não foi possível corrigir o preço')
    },
  })

  const submitPriceChange = async () => {
    const nextTotal = Number(priceTotal)
    const lotPrice = data?.lot_price != null ? Number(data.lot_price) : null
    let confirmDeviation = false
    if (isSignificantPriceDeviation(lotPrice, nextTotal)) {
      const ok = await confirm({
        title: 'Desvio significativo de preço',
        description: `O preço informado (${formatMoney(nextTotal)}) difere mais de 20% do preço do lote (${formatMoney(lotPrice ?? 0)}). Confirma que pretende gravar este valor?`,
        confirmLabel: 'Confirmar e gravar',
      })
      if (!ok) return
      confirmDeviation = true
    }
    try {
      await priceMutation.mutateAsync(confirmDeviation)
    } catch (err) {
      const detail = (err as { response?: { data?: { detail?: string } } })?.response?.data
        ?.detail
      if (!confirmDeviation && isSignificantDeviationError(detail)) {
        const ok = await confirm({
          title: 'Desvio significativo de preço',
          description: String(detail),
          confirmLabel: 'Confirmar e gravar',
        })
        if (ok) await priceMutation.mutateAsync(true)
      }
    }
  }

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
    return <PageState loading skeleton="detail" loadingMessage="A carregar contrato…" />
  }

  if (isError || !data) {
    return (
      <PageState
        error
        errorTitle="Contrato não encontrado"
        errorDescription="O contrato solicitado não existe ou não tem permissão para o visualizar."
      />
    )
  }

  const canEdit = data.status !== 'cancelled' && data.status !== 'paid_off'
  const workflowManaged = Boolean(data.workflow_instance_id)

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
              {data.can_change_price && (
                <Button
                  variant="outline"
                  onClick={() => {
                    setPriceTotal(String(data.total_amount))
                    setPriceDown(String(data.down_payment))
                    setPriceReason('')
                    setPriceOpen(true)
                  }}
                >
                  Corrigir preço
                </Button>
              )}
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

      {data.has_administrative_price_change && (
        <DealPriceAdminBanner
          hasAdministrativeChange={data.has_administrative_price_change}
          priceVersion={data.price_version}
          history={data.price_change_history}
        />
      )}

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
              <span>{formatDate(data.contract_date)}</span>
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
          {workflowManaged ? (
            <p className="text-sm text-muted-foreground">
              Assinatura, activação e pagamentos são geridos no{' '}
              <Link
                to={`/sales/${data.workflow_instance_id}`}
                className="font-medium text-primary underline-offset-4 hover:underline"
              >
                fluxo do negócio
              </Link>
              .
            </p>
          ) : (
            <>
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
            </>
          )}
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle className="text-base">Plano de pagamentos</CardTitle>
        </CardHeader>
        <CardContent>
          {workflowManaged ? (
            <p className="text-sm text-muted-foreground">
              Consulta apenas. A entrada/quitação é confirmada pelo Caixa via tarefa financeira.
            </p>
          ) : null}
          <SalePaymentList
            payments={data.payments}
            onPay={workflowManaged ? undefined : (payment) => setPaymentTarget(payment)}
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

      <Dialog open={priceOpen} onOpenChange={setPriceOpen}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>Corrigir preço do negócio</DialogTitle>
          </DialogHeader>
          <div className="space-y-4">
            <div className="space-y-2">
              <Label htmlFor="price-total">Novo valor total (Mt)</Label>
              <Input
                id="price-total"
                type="number"
                min={0.01}
                step="0.01"
                value={priceTotal}
                onChange={(e) => setPriceTotal(e.target.value)}
              />
              {data.lot_price != null && (
                <p className="text-xs text-muted-foreground">
                  Preço de catálogo do lote: {formatMoney(data.lot_price)}
                </p>
              )}
            </div>
            {data.sale_modality !== 'cash' && (
              <div className="space-y-2">
                <Label htmlFor="price-down">Entrada (Mt)</Label>
                <Input
                  id="price-down"
                  type="number"
                  min={0}
                  step="0.01"
                  value={priceDown}
                  onChange={(e) => setPriceDown(e.target.value)}
                />
              </div>
            )}
            <div className="space-y-2">
              <Label htmlFor="price-reason">Motivo da correção</Label>
              <Textarea
                id="price-reason"
                rows={3}
                value={priceReason}
                onChange={(e) => setPriceReason(e.target.value)}
                placeholder="Ex.: valor introduzido sem os milhares"
              />
            </div>
          </div>
          <DialogFooter>
            <Button variant="outline" onClick={() => setPriceOpen(false)}>
              Cancelar
            </Button>
            <Button loading={priceMutation.isPending} onClick={() => void submitPriceChange()}>
              Guardar correção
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
