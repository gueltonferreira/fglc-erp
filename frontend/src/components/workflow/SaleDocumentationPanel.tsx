import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { EmptyState } from '@/components/common/EmptyState'
import { InlineLoader } from '@/components/feedback/LoadingScreen'
import { Download, FileText } from 'lucide-react'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { Label } from '@/components/ui/label'
import { notify } from '@/lib/notify'
import { notifyAxiosError } from '@/lib/api-error'
import { documentationService, postSaleService } from '@/services/documentation'
import { useConfirm } from '@/components/providers/ConfirmProvider'
import { Can } from '@/components/auth/Can'
import { PERMISSIONS } from '@/types/auth'

interface SaleDocumentationPanelProps {
  workflowId: string
  onRegisterClick?: () => void
}

export function SaleDocumentationPanel({ workflowId, onRegisterClick }: SaleDocumentationPanelProps) {
  const queryClient = useQueryClient()
  const confirm = useConfirm()

  const { data: items = [], isLoading } = useQuery({
    queryKey: ['documentation', workflowId],
    queryFn: () => documentationService.listForWorkflow(workflowId),
  })

  const duatMutation = useMutation({
    mutationFn: (handledByFglc: boolean) =>
      postSaleService.requestDuat({ workflow_instance_id: workflowId, handled_by_fglc: handledByFglc }),
    onSuccess: (service) => {
      void queryClient.invalidateQueries({ queryKey: ['post-sale'] })
      void queryClient.invalidateQueries({ queryKey: ['dashboard'] })
      notify.success(
        service.handled_by_fglc
          ? 'Serviço DUAT criado — acompanhe em Serviços Pós-Venda'
          : 'Pedido DUAT registado (sem serviço FGLC)',
      )
    },
    onError: (err) => notifyAxiosError(notify, err, 'Não foi possível solicitar o DUAT'),
  })

  const downloadMutation = useMutation({
    mutationFn: ({ id, fileName }: { id: string; fileName: string }) =>
      documentationService.downloadAttachment(id, fileName),
    onError: (err) => notifyAxiosError(notify, err, 'Não foi possível descarregar o ficheiro'),
  })

  const handleDuatRequest = async () => {
    const handled = await confirm({
      title: 'Solicitar DUAT',
      description: 'Este serviço será tratado pela FGLC?',
      confirmText: 'Sim, pela FGLC',
      cancelText: 'Não, apenas registar pedido',
    })
    duatMutation.mutate(handled)
  }

  return (
    <Card>
      <CardHeader className="flex flex-row items-center justify-between gap-4">
        <CardTitle className="text-base">Documentação da venda</CardTitle>
        <Can permission={PERMISSIONS.DOCUMENTS_CREATE}>
          {onRegisterClick && (
            <Button variant="outline" size="sm" onClick={onRegisterClick}>
              Registar documento
            </Button>
          )}
        </Can>
      </CardHeader>
      <CardContent className="space-y-4">
        <p className="text-sm text-muted-foreground">
          Registe documentos da venda com ficheiro anexo. A conclusão do negócio exige pelo menos um
          documento registado. Serviços administrativos (ex.: DUAT) são geridos em Serviços Pós-Venda.
        </p>

        <Can permission={PERMISSIONS.SERVICES_CREATE}>
          <Button variant="outline" size="sm" loading={duatMutation.isPending} onClick={() => void handleDuatRequest()}>
            Solicitar DUAT
          </Button>
        </Can>

        {isLoading ? (
          <InlineLoader message="A carregar documentos…" className="py-6" />
        ) : items.length === 0 ? (
          <EmptyState
            title="Nenhum documento registado"
            description="Registe contratos, recibos ou formulários de reserva para concluir o negócio."
            compact
          />
        ) : (
          <ul className="space-y-2 text-sm">
            {items.map((item) => (
              <li key={item.id} className="flex items-center justify-between rounded-md border p-3">
                <div className="flex items-start gap-3">
                  <FileText className="mt-0.5 h-4 w-4 text-muted-foreground" />
                  <div>
                    <p className="font-medium">{item.document_type_label}</p>
                    <Label className="text-xs text-muted-foreground">
                      {item.status_label}
                      {item.reference_number ? ` · ${item.reference_number}` : ''}
                      {item.issued_at
                        ? ` · ${new Date(item.issued_at).toLocaleDateString('pt-MZ')}`
                        : ''}
                    </Label>
                    {item.notes && (
                      <p className="mt-1 text-xs text-muted-foreground">{item.notes}</p>
                    )}
                    {item.attachments.length > 0 && (
                      <div className="mt-2 flex flex-wrap gap-2">
                        {item.attachments.map((attachment) => (
                          <Button
                            key={attachment.id}
                            size="sm"
                            variant="ghost"
                            className="h-7 px-2 text-xs"
                            loading={downloadMutation.isPending}
                            onClick={() =>
                              downloadMutation.mutate({
                                id: attachment.id,
                                fileName: attachment.file_name,
                              })
                            }
                          >
                            <Download className="mr-1 h-3 w-3" />
                            {attachment.file_name}
                          </Button>
                        ))}
                      </div>
                    )}
                  </div>
                </div>
              </li>
            ))}
          </ul>
        )}
      </CardContent>
    </Card>
  )
}
