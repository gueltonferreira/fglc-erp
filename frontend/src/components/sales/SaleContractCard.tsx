import { useState } from 'react'
import type { Contract } from '@/types/sales'
import { formatMoney } from '@/lib/sale-utils'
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
import { Download, Pencil } from 'lucide-react'
import { contractService } from '@/services/contracts'
import { notify } from '@/lib/notify'
import { notifyAxiosError } from '@/lib/api-error'
import { Can } from '@/components/auth/Can'
import { PERMISSIONS } from '@/types/auth'
import { useConfirm } from '@/components/providers/ConfirmProvider'
import { DealPriceAdminBanner } from '@/components/sales/DealPriceAdminBanner'
import {
  isSignificantDeviationError,
  isSignificantPriceDeviation,
} from '@/lib/deal-price'

interface SaleContractCardProps {
  contract: Contract
  onPriceChanged?: () => void
}

const STATUS_LABELS: Record<string, string> = {
  draft: 'Rascunho',
  signed: 'Assinado',
  active: 'Activo',
  paid_off: 'Quitado',
  cancelled: 'Cancelado',
}

export function SaleContractCard({ contract, onPriceChanged }: SaleContractCardProps) {
  const confirm = useConfirm()
  const [open, setOpen] = useState(false)
  const [totalAmount, setTotalAmount] = useState(String(contract.total_amount))
  const [downPayment, setDownPayment] = useState(String(contract.down_payment))
  const [reason, setReason] = useState('')
  const [loading, setLoading] = useState(false)

  const lotPrice = contract.lot_price != null ? Number(contract.lot_price) : null

  const openEditor = () => {
    setTotalAmount(String(contract.total_amount))
    setDownPayment(String(contract.down_payment))
    setReason('')
    setOpen(true)
  }

  const submit = async (confirmDeviation = false) => {
    const nextTotal = Number(totalAmount)
    if (
      !confirmDeviation &&
      isSignificantPriceDeviation(lotPrice, nextTotal)
    ) {
      const ok = await confirm({
        title: 'Desvio significativo de preço',
        description: `O preço informado (${formatMoney(nextTotal)}) difere mais de 20% do preço do lote (${formatMoney(lotPrice ?? 0)}). Confirma que pretende gravar este valor?`,
        confirmLabel: 'Confirmar e gravar',
      })
      if (!ok) return
      confirmDeviation = true
    }

    setLoading(true)
    try {
      await contractService.changePrice(contract.id, {
        total_amount: nextTotal,
        down_payment:
          contract.sale_modality === 'cash' ? nextTotal : Number(downPayment),
        reason,
        confirm_significant_deviation: confirmDeviation,
      })
      notify.success('Preço do negócio corrigido', 'Plano e saldo foram recalculados.')
      setOpen(false)
      onPriceChanged?.()
    } catch (err) {
      const detail = (err as { response?: { data?: { detail?: string } } })?.response?.data
        ?.detail
      if (!confirmDeviation && isSignificantDeviationError(detail)) {
        const ok = await confirm({
          title: 'Desvio significativo de preço',
          description: String(detail),
          confirmLabel: 'Confirmar e gravar',
        })
        if (ok) {
          setLoading(false)
          await submit(true)
          return
        }
      }
      notifyAxiosError(notify, err, 'Não foi possível corrigir o preço')
    } finally {
      setLoading(false)
    }
  }

  return (
    <Card>
      <CardHeader className="flex flex-row items-center justify-between pb-2">
        <CardTitle className="text-base">{contract.contract_number}</CardTitle>
        <div className="flex items-center gap-2">
          {contract.can_change_price && (
            <Can permission={PERMISSIONS.CONTRACTS_UPDATE}>
              <Button type="button" size="sm" variant="outline" onClick={openEditor}>
                <Pencil className="mr-1 h-3.5 w-3.5" />
                Corrigir preço
              </Button>
            </Can>
          )}
          <Button
            type="button"
            size="sm"
            variant="outline"
            onClick={() =>
              void contractService
                .downloadPdf(contract.id, `${contract.contract_number}.pdf`)
                .catch((err) => notifyAxiosError(notify, err, 'Não foi possível descarregar o contrato'))
            }
          >
            <Download className="mr-1 h-3.5 w-3.5" />
            PDF
          </Button>
          <Badge variant="outline">{STATUS_LABELS[contract.status] ?? contract.status}</Badge>
        </div>
      </CardHeader>
      <CardContent className="grid gap-2 text-sm sm:grid-cols-2">
        {contract.has_administrative_price_change && (
          <div className="sm:col-span-2">
            <DealPriceAdminBanner
              hasAdministrativeChange={contract.has_administrative_price_change}
              priceVersion={contract.price_version}
              history={contract.price_change_history}
            />
          </div>
        )}
        <div>
          <span className="text-muted-foreground">Modalidade: </span>
          {contract.sale_modality === 'cash' ? 'À vista' : 'Parcelado'}
        </div>
        <div>
          <span className="text-muted-foreground">Valor: </span>
          {formatMoney(contract.total_amount)}
        </div>
        <div>
          <span className="text-muted-foreground">Entrada: </span>
          {formatMoney(contract.down_payment)}
        </div>
        <div>
          <span className="text-muted-foreground">Prestações: </span>
          {contract.installment_count}
        </div>
      </CardContent>

      <Dialog open={open} onOpenChange={setOpen}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>Corrigir preço do negócio</DialogTitle>
          </DialogHeader>
          <div className="space-y-4 py-2">
            <div className="space-y-2">
              <Label htmlFor="deal-total">Novo valor total (Mt)</Label>
              <Input
                id="deal-total"
                type="number"
                min={0.01}
                step="0.01"
                value={totalAmount}
                onChange={(e) => setTotalAmount(e.target.value)}
              />
              {lotPrice != null && (
                <p className="text-xs text-muted-foreground">
                  Preço de catálogo do lote: {formatMoney(lotPrice)}
                </p>
              )}
            </div>
            {contract.sale_modality !== 'cash' && (
              <div className="space-y-2">
                <Label htmlFor="deal-down">Entrada (Mt)</Label>
                <Input
                  id="deal-down"
                  type="number"
                  min={0}
                  step="0.01"
                  value={downPayment}
                  onChange={(e) => setDownPayment(e.target.value)}
                />
              </div>
            )}
            <div className="space-y-2">
              <Label htmlFor="deal-reason">Motivo da correção</Label>
              <Textarea
                id="deal-reason"
                rows={3}
                value={reason}
                onChange={(e) => setReason(e.target.value)}
                placeholder="Ex.: valor introduzido sem os milhares (250 em vez de 250000)"
              />
            </div>
          </div>
          <DialogFooter>
            <Button type="button" variant="outline" onClick={() => setOpen(false)}>
              Cancelar
            </Button>
            <Button type="button" loading={loading} onClick={() => void submit()}>
              Guardar correção
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </Card>
  )
}
