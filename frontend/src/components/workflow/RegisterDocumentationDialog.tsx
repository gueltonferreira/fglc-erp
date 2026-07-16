import { useForm } from 'react-hook-form'
import { zodResolver } from '@hookform/resolvers/zod'
import { z } from 'zod'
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
import { Textarea } from '@/components/ui/textarea'
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from '@/components/ui/select'

export const REGISTER_DOCUMENT_TYPES = [
  { value: 'reservation', label: 'Documento de Reserva' },
  { value: 'desanexacao', label: 'Desanexação' },
  { value: 'duat', label: 'DUAT' },
  { value: 'contract', label: 'Contrato' },
  { value: 'final_receipt', label: 'Recibo' },
  { value: 'lot_plan', label: 'Planta' },
  { value: 'settlement_declaration', label: 'Declaração' },
  { value: 'delivery_act', label: 'Auto de Entrega' },
  { value: 'other', label: 'Outro' },
] as const

const ACCEPTED_FILE_TYPES = '.pdf,.jpg,.jpeg,.png'

const schema = z.object({
  document_type: z.string().min(1, 'Seleccione o tipo de documento'),
  reference_number: z.string().min(1, 'Indique o número do documento'),
  issued_at: z.string().min(1, 'Indique a data'),
  notes: z.string().optional(),
  file: z
    .custom<FileList>((value) => value instanceof FileList && value.length > 0, {
      message: 'Seleccione um ficheiro (PDF, JPG ou PNG)',
    })
    .refine(
      (files) => {
        const file = files?.[0]
        if (!file) return false
        const ext = file.name.split('.').pop()?.toLowerCase()
        return ext === 'pdf' || ext === 'jpg' || ext === 'jpeg' || ext === 'png'
      },
      { message: 'Apenas ficheiros PDF, JPG ou PNG são aceites' },
    ),
})

export type RegisterDocumentationFormValues = z.infer<typeof schema>

interface RegisterDocumentationDialogProps {
  open: boolean
  loading?: boolean
  onOpenChange: (open: boolean) => void
  onSubmit: (values: RegisterDocumentationFormValues) => void
}

export function RegisterDocumentationDialog({
  open,
  loading,
  onOpenChange,
  onSubmit,
}: RegisterDocumentationDialogProps) {
  const form = useForm<RegisterDocumentationFormValues>({
    resolver: zodResolver(schema),
    defaultValues: {
      document_type: 'contract',
      reference_number: '',
      issued_at: new Date().toISOString().slice(0, 10),
      notes: '',
    },
  })

  const handleOpenChange = (next: boolean) => {
    if (!next) {
      form.reset({
        document_type: 'contract',
        reference_number: '',
        issued_at: new Date().toISOString().slice(0, 10),
        notes: '',
      })
    }
    onOpenChange(next)
  }

  return (
    <Dialog open={open} onOpenChange={handleOpenChange}>
      <DialogContent className="max-w-lg">
        <DialogHeader>
          <DialogTitle>Registar Documento</DialogTitle>
        </DialogHeader>
        <Form {...form}>
          <form
            className="space-y-4"
            onSubmit={form.handleSubmit((values) => {
              onSubmit(values)
            })}
          >
            <FormField
              control={form.control}
              name="document_type"
              render={({ field }) => (
                <FormItem>
                  <FormLabel>Tipo de documento</FormLabel>
                  <Select value={field.value} onValueChange={field.onChange}>
                    <FormControl>
                      <SelectTrigger>
                        <SelectValue placeholder="Seleccionar tipo" />
                      </SelectTrigger>
                    </FormControl>
                    <SelectContent>
                      {REGISTER_DOCUMENT_TYPES.map((type) => (
                        <SelectItem key={type.value} value={type.value}>
                          {type.label}
                        </SelectItem>
                      ))}
                    </SelectContent>
                  </Select>
                  <FormMessage />
                </FormItem>
              )}
            />

            <FormField
              control={form.control}
              name="reference_number"
              render={({ field }) => (
                <FormItem>
                  <FormLabel>Número do documento</FormLabel>
                  <FormControl>
                    <Input {...field} placeholder="Ex.: DOC-2026-001" />
                  </FormControl>
                  <FormMessage />
                </FormItem>
              )}
            />

            <FormField
              control={form.control}
              name="issued_at"
              render={({ field }) => (
                <FormItem>
                  <FormLabel>Data</FormLabel>
                  <FormControl>
                    <Input type="date" {...field} />
                  </FormControl>
                  <FormMessage />
                </FormItem>
              )}
            />

            <FormField
              control={form.control}
              name="notes"
              render={({ field }) => (
                <FormItem>
                  <FormLabel>Observações</FormLabel>
                  <FormControl>
                    <Textarea {...field} rows={3} placeholder="Notas opcionais" />
                  </FormControl>
                  <FormMessage />
                </FormItem>
              )}
            />

            <FormField
              control={form.control}
              name="file"
              render={({ field: { onChange, ref, name, onBlur } }) => (
                <FormItem>
                  <FormLabel>Ficheiro</FormLabel>
                  <FormControl>
                    <Input
                      ref={ref}
                      name={name}
                      type="file"
                      accept={ACCEPTED_FILE_TYPES}
                      onBlur={onBlur}
                      onChange={(event) => onChange(event.target.files)}
                    />
                  </FormControl>
                  <FormMessage />
                </FormItem>
              )}
            />

            <DialogFooter>
              <Button type="button" variant="outline" onClick={() => handleOpenChange(false)}>
                Cancelar
              </Button>
              <Button type="submit" loading={loading}>
                Guardar
              </Button>
            </DialogFooter>
          </form>
        </Form>
      </DialogContent>
    </Dialog>
  )
}
