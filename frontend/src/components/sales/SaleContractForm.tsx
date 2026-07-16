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
import { formatMoney } from '@/lib/sale-utils'
import type { ContractCreatePayload } from '@/types/sales'

const schema = z
  .object({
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
  })

type FormValues = z.infer<typeof schema>

interface SaleContractFormProps {
  lotPrice?: number
  loading?: boolean
  onSubmit: (data: ContractCreatePayload) => void
}

export function SaleContractForm({ lotPrice, loading, onSubmit }: SaleContractFormProps) {
  const form = useForm<FormValues>({
    resolver: zodResolver(schema),
    defaultValues: {
      sale_modality: 'installment',
      down_payment: 0,
      installment_count: 6,
      notes: '',
    },
  })

  const modality = form.watch('sale_modality')

  return (
    <Form {...form}>
      <form
        className="space-y-4"
        onSubmit={form.handleSubmit((values) =>
          onSubmit({
            sale_modality: values.sale_modality,
            down_payment: values.sale_modality === 'cash' ? (lotPrice ?? 0) : values.down_payment,
            installment_count: values.sale_modality === 'cash' ? 1 : values.installment_count,
            notes: values.notes,
          }),
        )}
      >
        {lotPrice !== undefined && (
          <p className="text-sm text-muted-foreground">
            Preço do lote: {formatMoney(lotPrice)}
          </p>
        )}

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
