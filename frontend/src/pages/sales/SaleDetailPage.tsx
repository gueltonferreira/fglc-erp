import { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Link, useParams } from 'react-router-dom'
import { ArrowLeft } from 'lucide-react'
import { PageHeader } from '@/components/common/PageHeader'
import { SaleContractCard } from '@/components/sales/SaleContractCard'
import { SaleContractForm } from '@/components/sales/SaleContractForm'
import { SaleFinancialSummary } from '@/components/sales/SaleFinancialSummary'
import { SalePaymentDialog } from '@/components/sales/SalePaymentDialog'
import { SalePaymentList } from '@/components/sales/SalePaymentList'
import { SaleProgressStepper } from '@/components/sales/SaleProgressStepper'
import { WorkflowPanel } from '@/components/workflow/WorkflowPanel'
import { WorkflowStateBadge } from '@/components/workflow/WorkflowTimeline'
import { Can } from '@/components/auth/Can'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { notify } from '@/lib/notify'
import { canCreateContract } from '@/lib/sale-utils'
import { lotService } from '@/services/resources'
import { reservationService } from '@/services/reservations'
import { salesService } from '@/services/sales'
import type { Payment } from '@/types/sales'
import { PERMISSIONS } from '@/types/auth'

export function SaleDetailPage() {
  const { id } = useParams<{ id: string }>()
  const queryClient = useQueryClient()
  const [paymentTarget, setPaymentTarget] = useState<Payment | null>(null)

  const { data, isLoading, isError } = useQuery({
    queryKey: ['sales', id],
    queryFn: () => salesService.get(id!),
    enabled: !!id,
  })

  const { data: lotData } = useQuery({
    queryKey: ['lots', data?.workflow.lot_id],
    queryFn: () => lotService.get(data!.workflow.lot_id!),
    enabled: !!data?.workflow.lot_id,
  })

  const createContractMutation = useMutation({
    mutationFn: (payload: Parameters<typeof salesService.createContract>[1]) =>
      salesService.createContract(id!, payload),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['sales'] })
      notify.success('Contrato criado com plano de pagamentos')
    },
    onError: (err: { response?: { data?: { detail?: string } } }) => {
      notify.error(err.response?.data?.detail ?? 'Não foi possível criar o contrato')
    },
  })

  const reserveMutation = useMutation({
    mutationFn: (payload: {
      client_id: string
      lot_id: string
      lead_id: string | null | undefined
    }) =>
      reservationService.create({
        ...payload,
        workflow_instance_id: id!,
      }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['sales'] })
      queryClient.invalidateQueries({ queryKey: ['reservations'] })
      notify.success('Reserva de lote registada')
    },
    onError: (err: { response?: { data?: { detail?: string } } }) => {
      notify.error(err.response?.data?.detail ?? 'Não foi possível criar a reserva')
    },
  })

  const payMutation = useMutation({
    mutationFn: ({
      contractId,
      paymentId,
      values,
    }: {
      contractId: string
      paymentId: string
      values: { amount_paid: number; payment_method?: string; bank_reference?: string }
    }) => salesService.registerPayment(contractId, paymentId, values),
    onSuccess: (result) => {
      queryClient.invalidateQueries({ queryKey: ['sales'] })
      setPaymentTarget(null)
      notify.success(`Pagamento registado — recibo ${result.receipt.receipt_number}`)
    },
    onError: (err: { response?: { data?: { detail?: string } } }) => {
      notify.error(err.response?.data?.detail ?? 'Não foi possível registar o pagamento')
    },
  })

  if (isLoading) {
    return <p className="text-sm text-muted-foreground">A carregar venda…</p>
  }

  if (isError || !data) {
    return <p className="text-sm text-destructive">Venda não encontrada.</p>
  }

  const workflow = data.workflow
  const showContractForm =
    !data.contract && canCreateContract(workflow.current_state) && workflow.lot_id && workflow.client_id
  const showReserveAction =
    workflow.client_id &&
    workflow.lot_id &&
    ['qualified', 'visit_scheduled'].includes(workflow.current_state)

  return (
    <div className="space-y-6">
      <div className="flex items-center gap-3">
        <Button variant="ghost" size="icon" asChild>
          <Link to="/sales">
            <ArrowLeft className="h-4 w-4" />
          </Link>
        </Button>
        <PageHeader
          title={workflow.reference_number}
          description="Negócio — venda completa de lote"
          actions={
            <div className="flex flex-wrap items-center gap-2">
              {showReserveAction && (
                <Can permission={PERMISSIONS.RESERVATIONS_CREATE}>
                  <Button
                    size="sm"
                    variant="outline"
                    disabled={reserveMutation.isPending}
                    onClick={() =>
                      reserveMutation.mutate({
                        client_id: workflow.client_id!,
                        lot_id: workflow.lot_id!,
                        lead_id: workflow.lead_id,
                      })
                    }
                  >
                    Criar reserva
                  </Button>
                </Can>
              )}
              <WorkflowStateBadge
                state={workflow.current_state}
                label={workflow.current_state_label}
              />
            </div>
          }
        />
      </div>

      <Card>
        <CardHeader>
          <CardTitle className="text-base">Progresso da venda</CardTitle>
        </CardHeader>
        <CardContent>
          <SaleProgressStepper currentState={workflow.current_state} />
        </CardContent>
      </Card>

      <div className="grid gap-6 lg:grid-cols-2">
        <div className="space-y-6">
          {data.contract ? (
            <>
              <SaleContractCard contract={data.contract} />
              {data.summary && <SaleFinancialSummary summary={data.summary} />}
              <Card>
                <CardHeader>
                  <CardTitle className="text-base">Prestações</CardTitle>
                </CardHeader>
                <CardContent>
                  <SalePaymentList
                    payments={data.contract.payments}
                    onPay={(payment) => setPaymentTarget(payment)}
                  />
                </CardContent>
              </Card>
            </>
          ) : showContractForm ? (
            <Can permission={PERMISSIONS.CONTRACTS_CREATE}>
              <Card>
                <CardHeader>
                  <CardTitle className="text-base">Criar contrato</CardTitle>
                </CardHeader>
                <CardContent>
                  <SaleContractForm
                    lotPrice={lotData ? Number(lotData.price) : undefined}
                    loading={createContractMutation.isPending}
                    onSubmit={(payload) => createContractMutation.mutate(payload)}
                  />
                </CardContent>
              </Card>
            </Can>
          ) : (
            <Card>
              <CardContent className="py-6 text-sm text-muted-foreground">
                Associe cliente e lote e avance até Reserva para criar o contrato.
              </CardContent>
            </Card>
          )}
        </div>

        <div>
          {workflow.lead_id && (
            <WorkflowPanel
              leadId={workflow.lead_id}
              developmentId={workflow.development_id}
            />
          )}
        </div>
      </div>

      <SalePaymentDialog
        payment={paymentTarget}
        open={!!paymentTarget}
        loading={payMutation.isPending}
        onOpenChange={(open) => !open && setPaymentTarget(null)}
        onSubmit={(values) => {
          if (!data.contract || !paymentTarget) return
          payMutation.mutate({
            contractId: data.contract.id,
            paymentId: paymentTarget.id,
            values,
          })
        }}
      />
    </div>
  )
}
