import { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Link } from 'react-router-dom'
import { PageHeader } from '@/components/common/PageHeader'
import { EmptyState } from '@/components/common/EmptyState'
import { InlineLoader } from '@/components/feedback/LoadingScreen'
import { useConfirm } from '@/components/providers/ConfirmProvider'
import { Can } from '@/components/auth/Can'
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
import { notify } from '@/lib/notify'
import { notifyAxiosError } from '@/lib/api-error'
import { formatDate } from '@/lib/locale'
import { formatMoney } from '@/lib/sale-utils'
import { postSaleService, type PostSaleServiceItem } from '@/services/documentation'
import { PERMISSIONS } from '@/types/auth'
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from '@/components/ui/table'

export function PostSaleServicesPage() {
  const queryClient = useQueryClient()
  const confirm = useConfirm()
  const [selectedId, setSelectedId] = useState<string | null>(null)
  const [payOpen, setPayOpen] = useState(false)
  const [amountPaid, setAmountPaid] = useState('')
  const [paymentMethod, setPaymentMethod] = useState('numerario')

  const { data, isLoading } = useQuery({
    queryKey: ['post-sale', 'list'],
    queryFn: () => postSaleService.list({ limit: 100 }),
  })

  const { data: selected, isLoading: detailLoading } = useQuery({
    queryKey: ['post-sale', selectedId],
    queryFn: () => postSaleService.get(selectedId!),
    enabled: !!selectedId,
  })

  const invalidate = () => {
    void queryClient.invalidateQueries({ queryKey: ['post-sale'] })
    void queryClient.invalidateQueries({ queryKey: ['dashboard'] })
  }

  const payMutation = useMutation({
    mutationFn: () =>
      postSaleService.pay(selectedId!, {
        amount_paid: Number(amountPaid),
        payment_method: paymentMethod,
      }),
    onSuccess: () => {
      notify.success('Pagamento registado')
      setPayOpen(false)
      setAmountPaid('')
      invalidate()
    },
    onError: (err) => notifyAxiosError(notify, err, 'Não foi possível registar o pagamento'),
  })

  const closeMutation = useMutation({
    mutationFn: () => postSaleService.close(selectedId!),
    onSuccess: () => {
      notify.success('Serviço encerrado')
      invalidate()
    },
    onError: (err) => notifyAxiosError(notify, err, 'Não foi possível encerrar o serviço'),
  })

  const openService = (service: PostSaleServiceItem) => {
    setSelectedId(service.id)
  }

  const handleClose = async () => {
    const ok = await confirm({
      title: 'Encerrar serviço',
      description: 'Confirma o encerramento deste serviço pós-venda?',
      confirmText: 'Encerrar',
    })
    if (ok) closeMutation.mutate()
  }

  const canPay = selected && ['pending_payment', 'in_progress', 'requested'].includes(selected.status)
  const canClose = selected && selected.status === 'in_progress'

  return (
    <div className="space-y-6">
      <PageHeader
        title="Serviços Pós-Venda"
        description="DUAT, desanexações, certidões e outros serviços administrativos"
      />

      <div className="grid gap-6 lg:grid-cols-[1.4fr_1fr]">
        <Card>
          <CardHeader>
            <CardTitle className="text-base">Serviços activos</CardTitle>
          </CardHeader>
          <CardContent>
            {isLoading ? (
              <InlineLoader message="A carregar serviços…" className="py-8" />
            ) : !data?.items.length ? (
              <EmptyState
                title="Sem serviços registados"
                description="Os serviços pós-venda aparecerão aqui quando forem criados a partir de negócios."
                compact
              />
            ) : (
              <Table>
                <TableHeader>
                  <TableRow>
                    <TableHead>Referência</TableHead>
                    <TableHead>Tipo</TableHead>
                    <TableHead>Estado</TableHead>
                    <TableHead>Valor</TableHead>
                    <TableHead>FGLC</TableHead>
                  </TableRow>
                </TableHeader>
                <TableBody>
                  {data.items.map((service) => (
                    <TableRow
                      key={service.id}
                      className={selectedId === service.id ? 'bg-muted/50' : 'cursor-pointer'}
                      onClick={() => openService(service)}
                    >
                      <TableCell>{service.reference_number}</TableCell>
                      <TableCell>{service.service_type_label}</TableCell>
                      <TableCell>
                        <Badge variant="outline">{service.status_label}</Badge>
                      </TableCell>
                      <TableCell>{formatMoney(service.amount)}</TableCell>
                      <TableCell>{service.handled_by_fglc ? 'Sim' : 'Não'}</TableCell>
                    </TableRow>
                  ))}
                </TableBody>
              </Table>
            )}
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle className="text-base">Detalhe do serviço</CardTitle>
          </CardHeader>
          <CardContent className="space-y-4">
            {!selectedId ? (
              <EmptyState
                title="Nenhum serviço seleccionado"
                description="Seleccione um serviço na lista para ver detalhes e acções disponíveis."
                compact
              />
            ) : detailLoading || !selected ? (
              <InlineLoader message="A carregar detalhe…" className="py-8" />
            ) : (
              <>
                <div className="space-y-2 text-sm">
                  <div className="flex justify-between">
                    <span className="text-muted-foreground">Referência</span>
                    <span className="font-medium">{selected.reference_number}</span>
                  </div>
                  <div className="flex justify-between">
                    <span className="text-muted-foreground">Tipo</span>
                    <span>{selected.service_type_label}</span>
                  </div>
                  <div className="flex justify-between">
                    <span className="text-muted-foreground">Estado</span>
                    <Badge variant="outline">{selected.status_label}</Badge>
                  </div>
                  <div className="flex justify-between">
                    <span className="text-muted-foreground">Valor</span>
                    <span>{formatMoney(selected.amount)}</span>
                  </div>
                  <div className="flex justify-between">
                    <span className="text-muted-foreground">Criado em</span>
                    <span>{formatDate(selected.created_at)}</span>
                  </div>
                  {selected.workflow_instance_id && (
                    <div className="flex justify-between">
                      <span className="text-muted-foreground">Negócio</span>
                      <Link
                        to={`/sales/${selected.workflow_instance_id}`}
                        className="font-medium text-primary underline-offset-4 hover:underline"
                      >
                        Ver negócio
                      </Link>
                    </div>
                  )}
                  {selected.notes && (
                    <div>
                      <p className="text-muted-foreground">Observações</p>
                      <p className="mt-1 whitespace-pre-wrap">{selected.notes}</p>
                    </div>
                  )}
                </div>

                <div className="flex flex-wrap gap-2">
                  <Can permission={PERMISSIONS.SERVICES_EDIT}>
                    {canPay && (
                      <Button size="sm" onClick={() => setPayOpen(true)}>
                        Registar pagamento
                      </Button>
                    )}
                  </Can>
                  <Can permission={PERMISSIONS.SERVICES_CLOSE}>
                    {canClose && (
                      <Button
                        size="sm"
                        variant="outline"
                        loading={closeMutation.isPending}
                        onClick={() => void handleClose()}
                      >
                        Encerrar serviço
                      </Button>
                    )}
                  </Can>
                </div>
              </>
            )}
          </CardContent>
        </Card>
      </div>

      <Dialog open={payOpen} onOpenChange={setPayOpen}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>Registar pagamento</DialogTitle>
          </DialogHeader>
          <div className="space-y-4">
            <div className="space-y-2">
              <Label htmlFor="amount-paid">Valor pago (Mt)</Label>
              <Input
                id="amount-paid"
                type="number"
                min={0}
                step={0.01}
                value={amountPaid}
                onChange={(e) => setAmountPaid(e.target.value)}
              />
            </div>
            <div className="space-y-2">
              <Label htmlFor="payment-method">Método</Label>
              <Input
                id="payment-method"
                value={paymentMethod}
                onChange={(e) => setPaymentMethod(e.target.value)}
              />
            </div>
          </div>
          <DialogFooter>
            <Button variant="outline" onClick={() => setPayOpen(false)}>
              Cancelar
            </Button>
            <Button
              loading={payMutation.isPending}
              disabled={!amountPaid || Number(amountPaid) <= 0}
              onClick={() => payMutation.mutate()}
            >
              Confirmar
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </div>
  )
}
