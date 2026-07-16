import { useForm } from 'react-hook-form'
import { zodResolver } from '@hookform/resolvers/zod'
import { z } from 'zod'
import type { Payment } from '@/types/sales'
import { formatMoney, formatPaymentOwed } from '@/lib/sale-utils'
import { Button } from '@/components/ui/button'
import {
  Dialog,
  DialogContent,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from '@/components/ui/dialog'
import {
  Form,
  FormControl,
  FormField,
  FormItem,
  FormLabel,
  FormMessage,
} from '@/components/ui/form'
import { Input } from '@/components/ui/input'

const schema = z.object({
  amount_paid: z.coerce.number().positive('Valor deve ser maior que zero'),
  payment_method: z.string().optional(),
  bank_reference: z.string().optional(),
})

type FormValues = z.infer<typeof schema>

interface SalePaymentDialogProps {
  payment: Payment | null
  open: boolean
  loading?: boolean
  onOpenChange: (open: boolean) => void
  onSubmit: (values: FormValues) => void
}

export function SalePaymentDialog({
  payment,
  open,
  loading,
  onOpenChange,
  onSubmit,
}: SalePaymentDialogProps) {
  const owed = payment ? Number(payment.current_balance ?? 0) || undefined : undefined

  const form = useForm<FormValues>({
    resolver: zodResolver(schema),
    values: payment
      ? {
          amount_paid: owed ?? Number(payment.amount_due) - Number(payment.amount_paid),
          payment_method: 'numerario',
          bank_reference: '',
        }
      : undefined,
  })

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent>
        <DialogHeader>
          <DialogTitle>Registar pagamento</DialogTitle>
        </DialogHeader>
        {payment && (
          <p className="text-sm text-muted-foreground">
            Saldo em dívida: {formatPaymentOwed(payment)}
            {Number(payment.amount_paid) > 0 && (
              <> · Já pago: {formatMoney(payment.amount_paid)}</>
            )}
          </p>
        )}
        <Form {...form}>
          <form className="space-y-4" onSubmit={form.handleSubmit(onSubmit)}>
            <FormField
              control={form.control}
              name="amount_paid"
              render={({ field }) => (
                <FormItem>
                  <FormLabel>Valor pago (Mt)</FormLabel>
                  <FormControl>
                    <Input type="number" min={0} step="0.01" {...field} />
                  </FormControl>
                  <FormMessage />
                </FormItem>
              )}
            />
            <FormField
              control={form.control}
              name="payment_method"
              render={({ field }) => (
                <FormItem>
                  <FormLabel>Método</FormLabel>
                  <FormControl>
                    <Input placeholder="Transferência, numerário…" {...field} />
                  </FormControl>
                  <FormMessage />
                </FormItem>
              )}
            />
            <FormField
              control={form.control}
              name="bank_reference"
              render={({ field }) => (
                <FormItem>
                  <FormLabel>Referência</FormLabel>
                  <FormControl>
                    <Input {...field} />
                  </FormControl>
                  <FormMessage />
                </FormItem>
              )}
            />
            <DialogFooter>
              <Button type="button" variant="outline" onClick={() => onOpenChange(false)}>
                Cancelar
              </Button>
              <Button type="submit" loading={loading}>
                Confirmar pagamento
              </Button>
            </DialogFooter>
          </form>
        </Form>
      </DialogContent>
    </Dialog>
  )
}
