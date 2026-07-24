import { useEffect } from 'react'
import { useForm } from 'react-hook-form'
import { zodResolver } from '@hookform/resolvers/zod'
import { z } from 'zod'
import { Button } from '@/components/ui/button'
import {
  Form,
  FormControl,
  FormField,
  FormItem,
  FormLabel,
  FormMessage,
} from '@/components/ui/form'
import { Input } from '@/components/ui/input'
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from '@/components/ui/select'
import { Textarea } from '@/components/ui/textarea'
import { useConfirm } from '@/components/providers/ConfirmProvider'
import { formatMoney } from '@/lib/sale-utils'
import { isSignificantPriceDeviation } from '@/lib/deal-price'
import type { ContractCreatePayload } from '@/types/sales'

const schema = z
  .object({
    total_amount: z.coerce.number().positive('Preço do negócio deve ser maior que zero'),
    sale_modality: z.enum(['cash', 'installment']),
    down_payment: z.coerce.number().min(0),
    installment_count: z.coerce.number().min(1).max(6),
    notes: z.string().optional(),
  })
  .superRefine((data, ctx) => {
    if (data.sale_modality === 'installment' && data.down_payment <= 0) {
      ctx.addIssue({
        code: 'custom',
        message: 'Entrada deve ser maior que zero',
        path: ['down_payment'],
      })
    }
    if (data.sale_modality === 'installment' && data.down_payment >= data.total_amount) {
      ctx.addIssue({
        code: 'custom',
        message: 'Entrada deve ser inferior ao preço do negócio',
        path: ['down_payment'],
      })
    }
  })

type FormValues = z.infer<typeof schema>

interface SaleContractFormProps {
  lotPrice?: number
  loading?: boolean
  onSubmit: (data: ContractCreatePayload) => void
}

export function SaleContractForm({ lotPrice, loading, onSubmit }: SaleContractFormProps) {
  const confirm = useConfirm()
  const form = useForm<FormValues>({
    resolver: zodResolver(schema),
    defaultValues: {
      total_amount: lotPrice ?? 0,
      sale_modality: 'installment',
      down_payment: 0,
      installment_count: 6,
      notes: '',
    },
  })

  useEffect(() => {
    if (lotPrice != null && Number(form.getValues('total_amount')) <= 0) {
      form.setValue('total_amount', lotPrice)
    }
  }, [lotPrice, form])

  const modality = form.watch('sale_modality')
  const totalAmount = form.watch('total_amount')

  return (
    <Form {...form}>
      <form
        className="space-y-4"
        onSubmit={form.handleSubmit(async (values) => {
          let confirmDeviation = false
          if (isSignificantPriceDeviation(lotPrice, values.total_amount)) {
            const ok = await confirm({
              title: 'Desvio significativo de preço',
              description: `O preço informado (${formatMoney(values.total_amount)}) difere mais de 20% do preço do lote (${formatMoney(lotPrice ?? 0)}). Confirma que pretende gravar este valor?`,
              confirmLabel: 'Confirmar e gravar',
            })
            if (!ok) return
            confirmDeviation = true
          }
          onSubmit({
            sale_modality: values.sale_modality,
            total_amount: values.total_amount,
            down_payment: values.sale_modality === 'cash' ? values.total_amount : values.down_payment,
            installment_count: values.sale_modality === 'cash' ? 1 : values.installment_count,
            notes: values.notes,
            confirm_significant_deviation: confirmDeviation,
          })
        })}
      >
        <FormField
          control={form.control}
          name="total_amount"
          render={({ field }) => (
            <FormItem>
              <FormLabel>Preço do negócio (Mt)</FormLabel>
              <FormControl>
                <Input type="number" min={0.01} step="0.01" {...field} />
              </FormControl>
              {lotPrice != null && (
                <p className="text-xs text-muted-foreground">
                  Preço de catálogo do lote: {formatMoney(lotPrice)}
                </p>
              )}
              <FormMessage />
            </FormItem>
          )}
        />

        <FormField
          control={form.control}
          name="sale_modality"
          render={({ field }) => (
            <FormItem>
              <FormLabel>Modalidade</FormLabel>
              <Select value={field.value} onValueChange={field.onChange}>
                <FormControl>
                  <SelectTrigger>
                    <SelectValue />
                  </SelectTrigger>
                </FormControl>
                <SelectContent>
                  <SelectItem value="installment">Pagamento Parcial (entrada + prestações)</SelectItem>
                  <SelectItem value="cash">Pagamento Total (quitação na reserva)</SelectItem>
                </SelectContent>
              </Select>
              <FormMessage />
            </FormItem>
          )}
        />

        {modality === 'installment' && (
          <>
            <FormField
              control={form.control}
              name="down_payment"
              render={({ field }) => (
                <FormItem>
                  <FormLabel>Entrada (Mt)</FormLabel>
                  <FormControl>
                    <Input type="number" min={0} step="0.01" {...field} />
                  </FormControl>
                  <p className="text-xs text-muted-foreground">
                    Total do negócio: {formatMoney(totalAmount || 0)}
                  </p>
                  <FormMessage />
                </FormItem>
              )}
            />
            <FormField
              control={form.control}
              name="installment_count"
              render={({ field }) => (
                <FormItem>
                  <FormLabel>Número de prestações (1–6)</FormLabel>
                  <FormControl>
                    <Input type="number" min={1} max={6} {...field} />
                  </FormControl>
                  <FormMessage />
                </FormItem>
              )}
            />
          </>
        )}

        <FormField
          control={form.control}
          name="notes"
          render={({ field }) => (
            <FormItem>
              <FormLabel>Observações</FormLabel>
              <FormControl>
                <Textarea rows={2} {...field} />
              </FormControl>
              <FormMessage />
            </FormItem>
          )}
        />

        <Button type="submit" loading={loading}>
          {modality === 'cash' ? 'Gerar código Caixa (quitação)' : 'Gerar código Caixa (entrada)'}
        </Button>
      </form>
    </Form>
  )
}
