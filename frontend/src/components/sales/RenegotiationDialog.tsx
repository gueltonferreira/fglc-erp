import { useEffect, useMemo, useState } from 'react'
import { useMutation, useQuery } from '@tanstack/react-query'
import { Plus, Trash2 } from 'lucide-react'
import { Button } from '@/components/ui/button'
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
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from '@/components/ui/table'
import { notify } from '@/lib/notify'
import { notifyAxiosError } from '@/lib/api-error'
import { formatMoney } from '@/lib/sale-utils'
import { financeService } from '@/services/finance'
import type { PlanItem } from '@/types/sales'

interface RenegotiationDialogProps {
  open: boolean
  onOpenChange: (open: boolean) => void
  contractId: string
  onSuccess?: () => void
}

function defaultRow(index: number): PlanItem {
  const due = new Date()
  due.setMonth(due.getMonth() + index)
  return {
    installment_number: index + 1,
    due_date: due.toISOString().slice(0, 10),
    amount_due: 0,
    sort_order: index + 1,
  }
}

export function RenegotiationDialog({
  open,
  onOpenChange,
  contractId,
  onSuccess,
}: RenegotiationDialogProps) {
  const { data: receivables = [] } = useQuery({
    queryKey: ['finance', 'receivables', contractId],
    queryFn: () => financeService.listReceivables(contractId),
    enabled: open && !!contractId,
  })

  const openBalance = useMemo(
    () => receivables.reduce((sum, item) => sum + Number(item.total_balance || 0), 0),
    [receivables],
  )

  const [rows, setRows] = useState<PlanItem[]>([defaultRow(0)])
  const [reason, setReason] = useState('')

  useEffect(() => {
    if (!open) return
    const perRow = openBalance > 0 ? Math.round((openBalance / 3) * 100) / 100 : 0
    setRows([
      defaultRow(0),
      { ...defaultRow(1), amount_due: perRow },
      { ...defaultRow(2), amount_due: perRow },
    ])
    setReason('')
  }, [open, openBalance])

  const distributed = rows.reduce((sum, row) => sum + Number(row.amount_due || 0), 0)
  const remainder = openBalance - distributed

  const mutation = useMutation({
    mutationFn: () =>
      financeService.renegotiate(contractId, {
        items: rows.map((row, index) => ({
          ...row,
          installment_number: index + 1,
          sort_order: index + 1,
        })),
        reason: reason.trim() || undefined,
      }),
    onSuccess: () => {
      notify.success('Plano renegociado com sucesso')
      onOpenChange(false)
      onSuccess?.()
    },
    onError: (err) => notifyAxiosError(notify, err, 'Não foi possível renegociar o plano'),
  })

  const updateRow = (index: number, field: keyof PlanItem, value: string | number) => {
    setRows((prev) => prev.map((row, i) => (i === index ? { ...row, [field]: value } : row)))
  }

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="max-w-2xl">
        <DialogHeader>
          <DialogTitle>Renegociar cobranças em aberto</DialogTitle>
        </DialogHeader>

        <div className="space-y-4">
          <p className="text-sm text-muted-foreground">
            Saldo em aberto: <span className="font-medium text-foreground">{formatMoney(openBalance)}</span>
            {' · '}
            {receivables.length} cobrança(s) pendente(s) serão marcadas como renegociadas.
          </p>

          <Table>
            <TableHeader>
              <TableRow>
                <TableHead>#</TableHead>
                <TableHead>Vencimento</TableHead>
                <TableHead>Valor (Mt)</TableHead>
                <TableHead />
              </TableRow>
            </TableHeader>
            <TableBody>
              {rows.map((row, index) => (
                <TableRow key={index}>
                  <TableCell>{index + 1}</TableCell>
                  <TableCell>
                    <Input
                      type="date"
                      value={row.due_date}
                      onChange={(e) => updateRow(index, 'due_date', e.target.value)}
                    />
                  </TableCell>
                  <TableCell>
                    <Input
                      type="number"
                      min={0}
                      step={0.01}
                      value={row.amount_due || ''}
                      onChange={(e) => updateRow(index, 'amount_due', Number(e.target.value))}
                    />
                  </TableCell>
                  <TableCell>
                    <Button
                      size="icon"
                      variant="ghost"
                      disabled={rows.length <= 1}
                      onClick={() => setRows((prev) => prev.filter((_, i) => i !== index))}
                    >
                      <Trash2 className="h-4 w-4" />
                    </Button>
                  </TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>

          <div className="flex items-center justify-between">
            <Button
              size="sm"
              variant="outline"
              onClick={() => setRows((prev) => [...prev, defaultRow(prev.length)])}
            >
              <Plus className="mr-1 h-4 w-4" />
              Adicionar prestação
            </Button>
            <span className={Math.abs(remainder) <= 0.01 ? 'text-green-600' : 'text-amber-600'}>
              Diferença: {formatMoney(remainder)}
            </span>
          </div>

          <div className="space-y-2">
            <Label htmlFor="renegotiation-reason">Motivo (opcional)</Label>
            <Textarea
              id="renegotiation-reason"
              rows={2}
              value={reason}
              onChange={(e) => setReason(e.target.value)}
              placeholder="Ex.: acordo comercial por atraso de obra"
            />
          </div>
        </div>

        <DialogFooter>
          <Button variant="outline" onClick={() => onOpenChange(false)}>
            Cancelar
          </Button>
          <Button
            loading={mutation.isPending}
            disabled={openBalance <= 0 || Math.abs(remainder) > 0.01}
            onClick={() => mutation.mutate()}
          >
            Confirmar renegociação
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  )
}
