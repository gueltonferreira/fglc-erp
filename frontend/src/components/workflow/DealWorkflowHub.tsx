import { useEffect, useMemo, useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Link } from 'react-router-dom'
import { ArrowLeft } from 'lucide-react'
import { PageHeader } from '@/components/common/PageHeader'
import { PageState } from '@/components/common/PageState'
import { SaleContractCard } from '@/components/sales/SaleContractCard'
import { SaleContractForm } from '@/components/sales/SaleContractForm'
import { FinanceHandoffPanel } from '@/components/sales/FinanceHandoffPanel'
import { SaleFinancialSummary } from '@/components/sales/SaleFinancialSummary'
import { SalePaymentDialog } from '@/components/sales/SalePaymentDialog'
import { SalePaymentList } from '@/components/sales/SalePaymentList'
import { OpenReceivablesPanel } from '@/components/sales/OpenReceivablesPanel'
import { PaymentPlanEditor } from '@/components/sales/PaymentPlanEditor'
import { RenegotiationDialog } from '@/components/sales/RenegotiationDialog'
import { SaleProgressStepper } from '@/components/sales/SaleProgressStepper'
import { SaleDocumentationPanel } from '@/components/workflow/SaleDocumentationPanel'
import {
  RegisterDocumentationDialog,
  type RegisterDocumentationFormValues,
} from '@/components/workflow/RegisterDocumentationDialog'
import { WorkflowStateBadge, WorkflowTimeline } from '@/components/workflow/WorkflowTimeline'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { Label } from '@/components/ui/label'
import { LotAssociationSearch } from '@/components/workflow/LotAssociationSearch'
import { useConfirm } from '@/components/providers/ConfirmProvider'
import { usePermission } from '@/hooks/usePermission'
import { useWorkflowOrchestrator } from '@/hooks/useWorkflowOrchestrator'
import { notifyAxiosError } from '@/lib/api-error'
import {
  canAdvanceWorkflow,
  filterLotBlockers,
  isFinanciallyReadyAtReservation,
  isPrimaryActionDisabled,
  isWorkflowSynchronized,
  resolveLinkedLotId,
  resolvePrimaryWorkflowAction,
} from '@/lib/workflow-guards'
import { isDownPayment } from '@/lib/sale-utils'
import {
  resolvePaymentPath,
  shouldShowInstallmentUi,
} from '@/lib/workflow-path'
import type { DocumentationListItem } from '@/services/documentation'
import { notify } from '@/lib/notify'
import { lotService } from '@/services/resources'
import { salesService } from '@/services/sales'
import { isWorkflowCancelPending, workflowService } from '@/services/workflow'
import { financeTasksService } from '@/services/finance-tasks'
import { documentationService } from '@/services/documentation'
import {
  saleQueryKey,
  workflowCommandQueryKey,
  WorkflowAdvanceBlockedError,
} from '@/services/workflow-orchestrator'
import type { Payment } from '@/types/sales'
import type { WorkflowAvailableLot } from '@/types/workflow'
import { PERMISSIONS } from '@/types/auth'

interface DealWorkflowHubProps {
  workflowId: string
}

export function DealWorkflowHub({ workflowId }: DealWorkflowHubProps) {
  const queryClient = useQueryClient()
  const confirm = useConfirm()
  const { hasPermission } = usePermission()
  const orchestrator = useWorkflowOrchestrator(workflowId)
  const [selectedLotId, setSelectedLotId] = useState<string>()
  const [selectedLotPreview, setSelectedLotPreview] = useState<WorkflowAvailableLot | null>(null)
  const [paymentTarget, setPaymentTarget] = useState<Payment | null>(null)
  const [registerDocOpen, setRegisterDocOpen] = useState(false)
  const [renegotiateOpen, setRenegotiateOpen] = useState(false)
  const canCancel = hasPermission(PERMISSIONS.WORKFLOW_SALES_CANCEL)
  // Sales never registers payments. Only Cashier / finance roles may register installments.
  const canRegisterWorkflowPayments =
    hasPermission(PERMISSIONS.FINANCE_TASKS_CONFIRM) ||
    hasPermission(PERMISSIONS.WORKFLOW_SALES_TRANSITION_FINANCIAL)

  const { data, isLoading, isError, isFetching: saleFetching } = useQuery({
    queryKey: saleQueryKey(workflowId),
    queryFn: () => salesService.get(workflowId),
  })

  const linkedLotId = data?.workflow.lot_id ?? undefined

  useEffect(() => {
    if (linkedLotId) {
      setSelectedLotId(linkedLotId)
    }
  }, [linkedLotId])

  const {
    data: command,
    isFetching: commandFetching,
  } = useQuery({
    queryKey: workflowCommandQueryKey(workflowId),
    queryFn: () => workflowService.getCommand(workflowId),
    enabled: !!workflowId,
  })

  const snapshot = useMemo(() => {
    if (!data || !command) return null
    return { sale: data, command }
  }, [data, command])

  useEffect(() => {
    if (!snapshot || isWorkflowSynchronized(snapshot)) return
    void orchestrator.syncSnapshot()
  }, [snapshot, orchestrator])

  const needsLotAssociation =
    command?.requires_payload === 'lot' || data?.workflow.current_state === 'qualified'

  const { data: lotData } = useQuery({
    queryKey: ['lots', linkedLotId],
    queryFn: () => lotService.get(linkedLotId!),
    enabled: !!linkedLotId,
  })

  const handleWorkflowError = (err: unknown, fallback: string) => {
    if (err instanceof WorkflowAdvanceBlockedError) {
      notify.error(err.message)
      return
    }
    notifyAxiosError(notify, err, fallback)
  }

  const registerDocMutation = useMutation({
    mutationFn: (values: RegisterDocumentationFormValues) => {
      const file = values.file[0]
      return documentationService.register(workflowId, {
        document_type: values.document_type,
        reference_number: values.reference_number,
        issued_at: values.issued_at,
        notes: values.notes,
        file,
      })
    },
    onSuccess: async (created: DocumentationListItem) => {
      queryClient.setQueryData<DocumentationListItem[]>(['documentation', workflowId], (current) => {
        const list = Array.isArray(current) ? current : []
        if (list.some((item) => item.id === created.id)) return list
        return [...list, created]
      })
      void queryClient.invalidateQueries({ queryKey: ['documentation', workflowId] })
      setRegisterDocOpen(false)
      registerDocMutation.reset()
      notify.success('Documento registado')

      const freshSnapshot = await orchestrator.syncSnapshot()
      if (
        freshSnapshot.sale.workflow.current_state === 'lot_delivered' &&
        canAdvanceWorkflow(freshSnapshot, {}).allowed
      ) {
        await orchestrator.advance({})
        notify.success('Negócio avançado')
      }
      await orchestrator.invalidateRelated()
    },
    onError: (err) => {
      notifyAxiosError(notify, err, 'Não foi possível registar o documento')
    },
  })

  const linkLotMutation = useMutation({
    mutationFn: (lotId: string) => workflowService.link(workflowId, { lot_id: lotId }),
    onSuccess: async (updated) => {
      queryClient.setQueryData(saleQueryKey(workflowId), (current: typeof data) =>
        current
          ? {
              ...current,
              workflow: {
                ...current.workflow,
                lot_id: updated.lot_id,
                development_id: updated.development_id,
              },
            }
          : current,
      )
      await orchestrator.invalidateRelated()
      notify.success('Lote associado')
    },
    onError: (err) => {
      notifyAxiosError(notify, err, 'Não foi possível associar o lote')
      setSelectedLotId(linkedLotId)
    },
  })

  const advanceMutation = useMutation({
    mutationFn: (payload: Parameters<typeof orchestrator.advance>[0]) => orchestrator.advance(payload),
    onSuccess: async (result) => {
      await orchestrator.invalidateRelated()
      notify.success(result.message ?? 'Operação concluída')
    },
    onError: (err) => handleWorkflowError(err, 'Não foi possível avançar o negócio'),
  })

  const payMutation = useMutation({
    mutationFn: (values: { amount_paid: number; payment_method?: string; bank_reference?: string }) =>
      orchestrator.advance({ payment: values }),
    onSuccess: async (result) => {
      setPaymentTarget(null)
      await orchestrator.invalidateRelated()
      notify.success(result.message ?? 'Pagamento registado')
    },
    onError: (err) => handleWorkflowError(err, 'Não foi possível registar o pagamento'),
  })

  const cancelMutation = useMutation({
    mutationFn: (observations: string) =>
      workflowService.transition(workflowId, { to_state: 'cancelled', observations }),
    onSuccess: async (result) => {
      await orchestrator.invalidateRelated()
      void queryClient.invalidateQueries({ queryKey: ['approvals'] })
      if (isWorkflowCancelPending(result)) {
        notify.success(result.message ?? 'Cancelamento enviado para aprovação')
        return
      }
      notify.success('Negócio cancelado')
    },
    onError: (err) => notifyAxiosError(notify, err, 'Não foi possível cancelar o negócio'),
  })

  const handoffMutation = useMutation({
    mutationFn: (payload: {
      contract?: {
        sale_modality: 'cash' | 'installment'
        total_amount?: number
        down_payment: number
        installment_count: number
        notes?: string
        confirm_significant_deviation?: boolean
      }
    }) =>
      financeTasksService.createHandoff(workflowId, {
        expected_state: data?.workflow.current_state ?? 'reservation',
        contract: payload.contract,
      }),
    onSuccess: async (task) => {
      await orchestrator.invalidateRelated()
      void queryClient.invalidateQueries({ queryKey: ['finance-tasks'] })
      notify.success(`Tarefa ${task.task_code} gerada — entregue ao Caixa`)
    },
    onError: (err) => notifyAxiosError(notify, err, 'Não foi possível gerar a tarefa financeira'),
  })

  const handleCancelSale = async () => {
    const ok = await confirm({
      title: 'Cancelar negócio?',
      description:
        'O lote será libertado após aprovação (quando exigida). Esta acção não pode ser desfeita.',
      confirmText: 'Pedir cancelamento',
      destructive: true,
    })
    if (!ok) return
    cancelMutation.mutate('Cancelamento solicitado pelo utilizador a partir do negócio')
  }

  const paymentPath = useMemo(
    () => (snapshot ? resolvePaymentPath(snapshot.sale.workflow, snapshot.sale.contract) : 'partial'),
    [snapshot],
  )

  const showInstallmentUi = snapshot
    ? shouldShowInstallmentUi(paymentPath, snapshot.sale.workflow.current_state)
    : false
  const needsContractForm =
    !!command &&
    !data?.contract &&
    (command.requires_payload === 'contract_handoff' ||
      command.requires_payload === 'contract_payment' ||
      command.requires_payload === 'finance_handoff')
  const showHandoffPanel =
    data?.workflow.current_state === 'reservation' &&
    !!command?.finance_task &&
    command.finance_task.status === 'pending'
  const showPlanEditor =
    showInstallmentUi &&
    data?.contract &&
    ['contract_signed', 'payment_plan'].includes(data.workflow.current_state)

  const handlePayById = (paymentId: string) => {
    // Reservation entrada is Finance Task only — never open Sales payment form.
    if (!canRegisterWorkflowPayments) return
    if (data?.workflow.current_state === 'reservation') return
    const payment = data?.contract?.payments.find((item) => item.id === paymentId)
    if (!payment) return
    if (paymentPath === 'partial' && isDownPayment(payment.installment_number)) {
      return
    }
    setPaymentTarget(payment)
  }

  const showPaymentSection =
    showInstallmentUi && !!data?.contract && data.workflow.current_state !== 'reservation'
  const showPaymentActions = showPaymentSection && canRegisterWorkflowPayments

  const effectiveLotId = resolveLinkedLotId(linkedLotId, selectedLotId)

  const opensRegisterModal =
    data?.workflow.current_state === 'lot_delivered' ||
    data?.workflow.current_state === 'documentation'

  const primaryAction = useMemo(() => {
    if (!snapshot) return null
    const action = resolvePrimaryWorkflowAction(snapshot)
    const visibleBlockers = filterLotBlockers(
      snapshot.command.blockers,
      effectiveLotId,
      linkLotMutation.isPending,
    )
    const syncing = saleFetching || commandFetching || action.type === 'sync_required'

    return {
      action,
      label: snapshot.command.action_label,
      disabled: isPrimaryActionDisabled(action, {
        pending:
          syncing ||
          advanceMutation.isPending ||
          payMutation.isPending ||
          handoffMutation.isPending ||
          linkLotMutation.isPending ||
          registerDocMutation.isPending,
        blockers: visibleBlockers.filter((b) => !b.startsWith('Aguardando Caixa')),
      }),
      blockers: visibleBlockers,
      syncing,
    }
  }, [
    snapshot,
    effectiveLotId,
    saleFetching,
    commandFetching,
    advanceMutation.isPending,
    payMutation.isPending,
    handoffMutation.isPending,
    linkLotMutation.isPending,
    registerDocMutation.isPending,
  ])

  const handleLotSelection = (lot: WorkflowAvailableLot) => {
    setSelectedLotId(lot.id)
    setSelectedLotPreview(lot)
    if (lot.id !== linkedLotId) {
      linkLotMutation.mutate(lot.id)
    }
  }

  const handlePrimaryAction = () => {
    if (!snapshot || !primaryAction) return
    const { action } = primaryAction

    switch (action.type) {
      case 'open_documentation':
        setRegisterDocOpen(true)
        return
      case 'open_contract_form':
        document.getElementById('reservation-contract-form')?.scrollIntoView({
          behavior: 'smooth',
          block: 'start',
        })
        return
      case 'create_finance_handoff':
        handoffMutation.mutate({})
        return
      case 'wait_cashier':
        notify.info('Entregue o código da tarefa ao Caixa e aguarde confirmação')
        return
      case 'advance':
        if (command?.requires_payload === 'lot' && !linkedLotId && selectedLotId) {
          advanceMutation.mutate({ lot_id: selectedLotId })
          return
        }
        advanceMutation.mutate({})
        return
      case 'link_lot':
        return
      case 'blocked':
        notify.error(action.decision?.message ?? 'Não é possível avançar neste momento')
        return
      case 'sync_required':
        void orchestrator.syncSnapshot()
        return
      default:
        return
    }
  }

  const linkedLotPreview = useMemo((): WorkflowAvailableLot | null => {
    if (selectedLotPreview?.id === linkedLotId) return selectedLotPreview
    if (!lotData) return selectedLotPreview
    return {
      id: lotData.id,
      development_id: lotData.development_id,
      lot_number: lotData.lot_number,
      block: lotData.block,
      lot_type: lotData.lot_type,
      width: lotData.width,
      length: lotData.length,
      area: lotData.area,
      price: lotData.price,
      status: lotData.status,
      registry_number: lotData.registry_number,
      development_name: lotData.development_name,
      development_code: lotData.development_code,
    }
  }, [linkedLotId, lotData, selectedLotPreview])

  if (isLoading) {
    return <PageState loading skeleton="detail" loadingMessage="A carregar negócio…" />
  }

  if (isError || !data || !command) {
    return (
      <PageState
        error
        errorTitle="Negócio não encontrado"
        errorDescription="O negócio solicitado não existe ou não tem permissão para o visualizar."
      />
    )
  }

  const workflow = data.workflow
  const isTerminal = ['completed', 'cancelled'].includes(workflow.current_state)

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
          description="Workflow do Negócio — conduza toda a venda aqui"
          actions={
            <div className="flex items-center gap-2">
              {!isTerminal && canCancel ? (
                <Button
                  variant="outline"
                  onClick={() => void handleCancelSale()}
                  loading={cancelMutation.isPending}
                  disabled={cancelMutation.isPending}
                >
                  Cancelar negócio
                </Button>
              ) : null}
              <WorkflowStateBadge state={workflow.current_state} label={workflow.current_state_label} />
            </div>
          }
        />
      </div>

      <Card>
        <CardHeader className="flex flex-row items-center justify-between gap-4">
          <CardTitle className="text-base">Progresso</CardTitle>
          {!isTerminal && primaryAction && (
            <Button
              disabled={primaryAction.disabled}
              loading={
                primaryAction.action.type === 'open_documentation'
                  ? registerDocMutation.isPending
                  : primaryAction.action.type === 'create_finance_handoff' ||
                      primaryAction.action.type === 'wait_cashier'
                    ? handoffMutation.isPending
                    : advanceMutation.isPending
              }
              onClick={handlePrimaryAction}
            >
              {primaryAction.syncing ? 'A sincronizar…' : primaryAction.label}
            </Button>
          )}
        </CardHeader>
        <CardContent className="space-y-4">
          <SaleProgressStepper currentState={workflow.current_state} paymentPath={paymentPath} />
          {primaryAction?.blockers.length ? (
            <ul className="text-sm text-amber-700 dark:text-amber-400">
              {primaryAction.blockers.map((blocker) => (
                <li key={blocker}>• {blocker}</li>
              ))}
            </ul>
          ) : null}
          {snapshot &&
          workflow.current_state === 'reservation' &&
          !isFinanciallyReadyAtReservation(snapshot) ? (
            <p className="text-sm text-muted-foreground">
              {paymentPath === 'full_cash'
                ? 'Gere o código para o Caixa e aguarde a confirmação da quitação.'
                : 'Gere o código para o Caixa e aguarde a confirmação da entrada.'}
            </p>
          ) : null}
        </CardContent>
      </Card>

      {opensRegisterModal && (
        <SaleDocumentationPanel
          workflowId={workflowId}
          onRegisterClick={() => setRegisterDocOpen(true)}
        />
      )}

      {workflow.current_state === 'completed' && (
        <SaleDocumentationPanel workflowId={workflowId} />
      )}

      {needsLotAssociation && (
        <Card>
          <CardHeader>
            <CardTitle className="text-base">Associar lote</CardTitle>
          </CardHeader>
          <CardContent>
            <LotAssociationSearch
              workflowId={workflowId}
              value={selectedLotId ?? linkedLotId}
              selectedLot={linkedLotPreview}
              disabled={linkLotMutation.isPending}
              onSelect={handleLotSelection}
            />
          </CardContent>
        </Card>
      )}

      {showHandoffPanel && command?.finance_task ? (
        <FinanceHandoffPanel task={command.finance_task} />
      ) : null}

      {needsContractForm && (
        <Card id="reservation-contract-form">
          <CardHeader>
            <CardTitle className="text-base">
              Definir contrato e gerar código para o Caixa
            </CardTitle>
          </CardHeader>
          <CardContent>
            <SaleContractForm
              lotPrice={lotData ? Number(lotData.price) : undefined}
              loading={handoffMutation.isPending}
              onSubmit={(contractPayload) => {
                handoffMutation.mutate({ contract: contractPayload })
              }}
            />
          </CardContent>
        </Card>
      )}

      <div className="grid gap-6 lg:grid-cols-2">
        <div className="space-y-6">
          {data.contract ? (
            <>
              <SaleContractCard
                contract={data.contract}
                onPriceChanged={() => void orchestrator.invalidateRelated()}
              />
              {data.summary && <SaleFinancialSummary summary={data.summary} />}
              {showPlanEditor && (
                <PaymentPlanEditor
                  contractId={data.contract.id}
                  totalAmount={Number(data.contract.total_amount)}
                  downPayment={Number(data.contract.down_payment)}
                  initialPayments={data.contract.payments}
                  onSaved={() => void orchestrator.invalidateRelated()}
                />
              )}
              <OpenReceivablesPanel
                contractId={data.contract.id}
                onPay={showPaymentActions ? handlePayById : undefined}
                onRenegotiate={
                  showPaymentActions ? () => setRenegotiateOpen(true) : undefined
                }
              />
              {showPaymentSection && (
                <Card>
                  <CardHeader>
                    <CardTitle className="text-base">Prestações</CardTitle>
                  </CardHeader>
                  <CardContent>
                    {!showPaymentActions ? (
                      <p className="mb-3 text-sm text-muted-foreground">
                        Consulta apenas. A entrada é confirmada pelo Caixa via tarefa financeira.
                      </p>
                    ) : null}
                    <SalePaymentList
                      payments={data.contract.payments}
                      onPay={
                        showPaymentActions
                          ? (payment) => handlePayById(payment.id)
                          : undefined
                      }
                    />
                  </CardContent>
                </Card>
              )}
            </>
          ) : (
            <Card>
              <CardContent className="py-6 text-sm text-muted-foreground">
                Defina o contrato e gere o código para o Caixa confirmar o pagamento.
              </CardContent>
            </Card>
          )}
        </div>

        <Card>
          <CardHeader>
            <CardTitle className="text-base">Histórico e auditoria</CardTitle>
          </CardHeader>
          <CardContent>
            <WorkflowTimeline transitions={workflow.transitions} />
          </CardContent>
        </Card>
      </div>

      <Card>
        <CardHeader>
          <CardTitle className="text-base">Resumo do negócio</CardTitle>
        </CardHeader>
        <CardContent className="grid gap-2 text-sm sm:grid-cols-2">
          <div>
            <Label className="text-xs text-muted-foreground">Cliente</Label>
            <p>{data.workflow.client_id ? 'Associado' : 'Pendente'}</p>
          </div>
          <div>
            <Label className="text-xs text-muted-foreground">Lote</Label>
            <p>{lotData ? `Lote ${lotData.lot_number}` : 'Pendente'}</p>
          </div>
        </CardContent>
      </Card>

      <RegisterDocumentationDialog
        open={registerDocOpen}
        loading={registerDocMutation.isPending}
        onOpenChange={(open) => {
          setRegisterDocOpen(open)
          if (!open) registerDocMutation.reset()
        }}
        onSubmit={(values) => registerDocMutation.mutate(values)}
      />

      {canRegisterWorkflowPayments ? (
        <SalePaymentDialog
          payment={paymentTarget}
          open={!!paymentTarget}
          loading={payMutation.isPending}
          onOpenChange={(open) => !open && setPaymentTarget(null)}
          onSubmit={(values) => payMutation.mutate(values)}
        />
      ) : null}

      {data.contract && (
        <RenegotiationDialog
          open={renegotiateOpen}
          onOpenChange={setRenegotiateOpen}
          contractId={data.contract.id}
          onSuccess={() => void orchestrator.invalidateRelated()}
        />
      )}
    </div>
  )
}

// Re-export para compatibilidade de testes legados
export {
  filterLotBlockers,
  findPendingDownPayment,
  resolveLinkedLotId,
} from '@/lib/workflow-guards'
