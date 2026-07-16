import { useEffect, useState } from 'react'
import { useMutation, useQueryClient } from '@tanstack/react-query'
import { Plus, Trash2, Wand2 } from 'lucide-react'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from '@/components/ui/select'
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
import { financeService } from '@/services/finance'
import type { Payment, PlanItem } from '@/types/sales'

interface PaymentPlanEditorProps {
  contractId: string
  totalAmount: number
  downPayment: number
  initialPayments?: Payment[]
  onSaved?: () => void
}

function futureInstallments(payments: Payment[]): PlanItem[] {
  return payments
    .filter(
      (payment) =>
        payment.installment_number != null &&
        ['pending', 'renegotiated', 'partial', 'overdue'].includes(payment.status),
    )
    .sort((a, b) => (a.sort_order ?? a.installment_number ?? 0) - (b.sort_order ?? b.installment_number ?? 0))
    .map((payment) => ({
      installment_number: payment.installment_number,
      due_date: payment.due_date,
      amount_due: Number(payment.amount_due),
      notes: payment.notes ?? null,
      sort_order: payment.sort_order ?? payment.installment_number ?? 0,
    }))
}

function emptyRow(index: number): PlanItem {
  return {
    installment_number: index + 1,
    due_date: new Date().toISOString().slice(0, 10),
    amount_due: 0,
    sort_order: index + 1,
  }
}

export function PaymentPlanEditor({
  contractId,
  totalAmount,
  downPayment,
  initialPayments = [],
  onSaved,
}: PaymentPlanEditorProps) {
  const queryClient = useQueryClient()
  const [rows, setRows] = useState<PlanItem[]>([emptyRow(0)])
  const [frequency, setFrequency] = useState('monthly')
  const [installmentCount, setInstallmentCount] = useState(12)

  useEffect(() => {
    const existing = futureInstallments(initialPayments)
    setRows(existing.length ? existing : [emptyRow(0)])
  }, [initialPayments])

  const sum = downPayment + rows.reduce((acc, r) => acc + Number(r.amount_due || 0), 0)
  const remaining = totalAmount - sum

  const saveMutation = useMutation({
    mutationFn: () =>
      financeService.applyPlan(contractId, {
        items: [
          {
            installment_number: null,
            due_date: new Date().toISOString().slice(0, 10),
            amount_due: downPayment,
            sort_order: 0,
          },
          ...rows.map((r, i) => ({ ...r, installment_number: i + 1, sort_order: i + 1 })),
        ],
        replace_future_only: true,
      }),
    onSuccess: () => {
      notify.success('Plano de pagamentos actualizado')
      void queryClient.invalidateQueries({ queryKey: ['sales'] })
      void queryClient.invalidateQueries({ queryKey: ['finance'] })
      onSaved?.()
    },
    onError: (err) => notifyAxiosError(notify, err, 'Não foi possível guardar o plano'),
  })

  const suggestMutation = useMutation({
    mutationFn: () =>
      financeService.suggestPlan(contractId, {
        frequency,
        installment_count: installmentCount,
      }),
    onSuccess: (items) => {
      setRows(items)
      notify.success('Plano sugerido aplicado ao editor')
    },
    onError: (err) => notifyAxiosError(notify, err, 'Não foi possível sugerir o plano'),
  })

  const updateRow = (index: number, field: keyof PlanItem, value: string | number) => {
    setRows((prev) => prev.map((row, i) => (i === index ? { ...row, [field]: value } : row)))
  }

  return (
    <Card>
      <CardHeader className="flex flex-row items-center justify-between gap-4">
        <CardTitle className="text-base">Editor do Plano de Pagamentos</CardTitle>
        <Button size="sm" variant="outline" onClick={() => setRows((prev) => [...prev, emptyRow(prev.length)])}>
          <Plus className="mr-1 h-4 w-4" />
          Adicionar prestação
        </Button>
      </CardHeader>
      <CardContent className="space-y-4">
        <div className="flex flex-wrap items-end gap-3 rounded-lg border bg-muted/30 p-3">
          <div className="space-y-1">
            <Label>Frequência</Label>
            <Select value={frequency} onValueChange={setFrequency}>
              <SelectTrigger className="w-36">
                <SelectValue />
              </SelectTrigger>
              <SelectContent>
                <SelectItem value="monthly">Mensal</SelectItem>
                <SelectItem value="quarterly">Trimestral</SelectItem>
                <SelectItem value="yearly">Anual</SelectItem>
              </SelectContent>
            </Select>
          </div>
          <div className="space-y-1">
            <Label htmlFor="installment-count">Prestações</Label>
            <Input
              id="installment-count"
              type="number"
              min={1}
              max={120}
              className="w-24"
              value={installmentCount}
              onChange={(e) => setInstallmentCount(Number(e.target.value))}
            />
          </div>
          <Button
            size="sm"
            variant="secondary"
            loading={suggestMutation.isPending}
            onClick={() => suggestMutation.mutate()}
          >
            <Wand2 className="mr-1 h-4 w-4" />
            Sugerir plano
          </Button>
        </div>

        <Table>
          <TableHeader>
            <TableRow>
              <TableHead>#</TableHead>
              <TableHead>Vencimento</TableHead>
              <TableHead>Valor (Mt)</TableHead>
              <TableHead>Observações</TableHead>
              <TableHead />
            </TableRow>
          </TableHeader>
          <TableBody>
            <TableRow>
              <TableCell>Entrada</TableCell>
              <TableCell>—</TableCell>
              <TableCell>{downPayment.toLocaleString('pt-MZ')}</TableCell>
              <TableCell />
              <TableCell />
            </TableRow>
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
                  <Input
                    value={row.notes ?? ''}
                    onChange={(e) => updateRow(index, 'notes', e.target.value)}
                    placeholder="Opcional"
                  />
                </TableCell>
                <TableCell>
                  <Button
                    size="icon"
                    variant="ghost"
                    onClick={() => setRows((prev) => prev.filter((_, i) => i !== index))}
                    disabled={rows.length <= 1}
                  >
                    <Trash2 className="h-4 w-4" />
                  </Button>
                </TableCell>
              </TableRow>
            ))}
          </TableBody>
        </Table>
        <div className="flex items-center justify-between text-sm">
          <span className={remaining === 0 ? 'text-green-600' : 'text-amber-600'}>
            Saldo a distribuir: {remaining.toLocaleString('pt-MZ')} Mt
          </span>
          <Button
            loading={saveMutation.isPending}
            disabled={Math.abs(remaining) > 0.01}
            onClick={() => saveMutation.mutate()}
          >
            Guardar plano
          </Button>
        </div>
      </CardContent>
    </Card>
  )
}
