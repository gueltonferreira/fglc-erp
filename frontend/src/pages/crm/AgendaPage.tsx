import { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Plus, Calendar, Clock, MapPin } from 'lucide-react'
import { formatDateTime } from '@/lib/locale'
import { EmptyState } from '@/components/common/EmptyState'
import { PageHeader } from '@/components/common/PageHeader'
import { Can } from '@/components/auth/Can'
import { Badge } from '@/components/ui/badge'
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
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from '@/components/ui/select'
import { Skeleton } from '@/components/ui/skeleton'
import { notify } from '@/lib/notify'
import { agendaService, leadService, reminderService } from '@/services/crm'
import { AGENDA_EVENT_TYPE_LABELS } from '@/types/crm'
import { PERMISSIONS } from '@/types/auth'

export function AgendaPage() {
  const queryClient = useQueryClient()
  const [dialogOpen, setDialogOpen] = useState(false)
  const [form, setForm] = useState({
    title: '',
    description: '',
    event_type: 'visit',
    scheduled_at: '',
    duration_minutes: 60,
    location: '',
    lead_id: '',
  })

  const { data, isLoading } = useQuery({
    queryKey: ['crm', 'agenda'],
    queryFn: () => agendaService.list({ limit: 100 }),
  })

  const { data: leads } = useQuery({
    queryKey: ['crm', 'leads', 'active'],
    queryFn: () => leadService.list({ limit: 100 }),
  })

  const { data: reminders } = useQuery({
    queryKey: ['crm', 'reminders', 'pending'],
    queryFn: () => reminderService.list({ pending_only: true, limit: 20 }),
  })

  const createMutation = useMutation({
    mutationFn: () =>
      agendaService.create({
        title: form.title,
        description: form.description || undefined,
        event_type: form.event_type,
        scheduled_at: new Date(form.scheduled_at).toISOString(),
        duration_minutes: form.duration_minutes,
        location: form.location || undefined,
        lead_id: form.lead_id || undefined,
      }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['crm', 'agenda'] })
      queryClient.invalidateQueries({ queryKey: ['crm', 'reminders'] })
      notify.success('Evento agendado com lembrete')
      setDialogOpen(false)
      setForm({ title: '', description: '', event_type: 'visit', scheduled_at: '', duration_minutes: 60, location: '', lead_id: '' })
    },
    onError: () => notify.error('Erro ao criar evento'),
  })

  const ackMutation = useMutation({
    mutationFn: (id: string) => reminderService.acknowledge(id),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['crm', 'reminders'] })
      notify.success('Lembrete confirmado')
    },
  })

  const updateStatusMutation = useMutation({
    mutationFn: ({ id, status }: { id: string; status: string }) =>
      agendaService.update(id, { status }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['crm', 'agenda'] })
      notify.success('Evento actualizado')
    },
    onError: () => notify.error('Não foi possível actualizar o evento'),
  })

  const activeLeads = (leads?.items ?? []).filter((l) => l.status !== 'converted' && l.status !== 'lost')

  return (
    <div className="space-y-6">
      <PageHeader
        title="Agenda Comercial"
        description="Visitas, reuniões e compromissos comerciais."
        actions={
          <Can permission={PERMISSIONS.CRM_AGENDA_MANAGE}>
            <Button size="sm" onClick={() => setDialogOpen(true)}>
              <Plus className="h-4 w-4" />
              Novo evento
            </Button>
          </Can>
        }
      />

      {(reminders?.items ?? []).length > 0 && (
        <div className="rounded-xl border bg-card p-4">
          <h3 className="mb-3 text-sm font-semibold">Lembretes pendentes</h3>
          <div className="space-y-2">
            {reminders!.items.map((r) => (
              <div key={r.id} className="flex items-center justify-between rounded-lg border p-3 text-sm">
                <div>
                  <p className="font-medium">{r.title}</p>
                  <p className="text-xs text-muted-foreground">
                    {formatDateTime(r.remind_at)}
                    {r.lead_name && ` · ${r.lead_name}`}
                  </p>
                </div>
                <Button size="sm" variant="outline" onClick={() => ackMutation.mutate(r.id)}>
                  Confirmar
                </Button>
              </div>
            ))}
          </div>
        </div>
      )}

      {isLoading ? (
        <div className="space-y-3">
          {Array.from({ length: 4 }).map((_, i) => (
            <Skeleton key={i} className="h-20 w-full rounded-xl" />
          ))}
        </div>
      ) : (
        <div className="space-y-3">
          {(data?.items ?? []).length === 0 && (
            <EmptyState
              icon={Calendar}
              title="Sem eventos agendados"
              description="Crie o primeiro evento para organizar visitas e reuniões com clientes."
              compact
            />
          )}
          {(data?.items ?? []).map((event) => (
            <div key={event.id} className="flex items-start gap-4 rounded-xl border bg-card p-4">
              <div className="flex h-12 w-12 shrink-0 flex-col items-center justify-center rounded-lg bg-primary/10 text-primary">
                <Calendar className="h-5 w-5" />
                <span className="text-[10px] font-bold">
                  {new Date(event.scheduled_at).getDate()}
                </span>
              </div>
              <div className="min-w-0 flex-1">
                <div className="flex flex-wrap items-center gap-2">
                  <h4 className="font-semibold">{event.title}</h4>
                  <Badge variant="secondary">{AGENDA_EVENT_TYPE_LABELS[event.event_type]}</Badge>
                  <Badge variant={event.status === 'completed' ? 'success' : 'outline'}>{event.status}</Badge>
                </div>
                <div className="mt-1 flex flex-wrap gap-3 text-xs text-muted-foreground">
                  <span className="flex items-center gap-1">
                    <Clock className="h-3 w-3" />
                    {formatDateTime(event.scheduled_at)} · {event.duration_minutes} min
                  </span>
                  {event.location && (
                    <span className="flex items-center gap-1">
                      <MapPin className="h-3 w-3" />
                      {event.location}
                    </span>
                  )}
                  {event.lead_name && <span>Lead: {event.lead_name}</span>}
                  {event.assigned_to_name && <span>· {event.assigned_to_name}</span>}
                </div>
                {event.description && (
                  <p className="mt-1 text-sm text-muted-foreground">{event.description}</p>
                )}
              </div>
              <Can permission={PERMISSIONS.CRM_AGENDA_MANAGE}>
                {event.status !== 'completed' && event.status !== 'cancelled' && (
                  <div className="flex shrink-0 flex-col gap-2">
                    <Button
                      size="sm"
                      variant="outline"
                      loading={updateStatusMutation.isPending}
                      onClick={() => updateStatusMutation.mutate({ id: event.id, status: 'completed' })}
                    >
                      Concluir
                    </Button>
                    <Button
                      size="sm"
                      variant="ghost"
                      loading={updateStatusMutation.isPending}
                      onClick={() => updateStatusMutation.mutate({ id: event.id, status: 'cancelled' })}
                    >
                      Cancelar
                    </Button>
                  </div>
                )}
              </Can>
            </div>
          ))}
        </div>
      )}

      <Dialog open={dialogOpen} onOpenChange={setDialogOpen}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>Novo evento na agenda</DialogTitle>
          </DialogHeader>
          <div className="space-y-4">
            <div>
              <Label>Título</Label>
              <Input value={form.title} onChange={(e) => setForm((f) => ({ ...f, title: e.target.value }))} />
            </div>
            <div className="grid grid-cols-2 gap-4">
              <div>
                <Label>Tipo</Label>
                <Select value={form.event_type} onValueChange={(v) => setForm((f) => ({ ...f, event_type: v }))}>
                  <SelectTrigger><SelectValue /></SelectTrigger>
                  <SelectContent>
                    {Object.entries(AGENDA_EVENT_TYPE_LABELS).map(([k, v]) => (
                      <SelectItem key={k} value={k}>{v}</SelectItem>
                    ))}
                  </SelectContent>
                </Select>
              </div>
              <div>
                <Label>Lead (opcional)</Label>
                <Select value={form.lead_id} onValueChange={(v) => setForm((f) => ({ ...f, lead_id: v }))}>
                  <SelectTrigger><SelectValue placeholder="Selecionar" /></SelectTrigger>
                  <SelectContent>
                    {activeLeads.map((l) => (
                      <SelectItem key={l.id} value={l.id}>{l.full_name}</SelectItem>
                    ))}
                  </SelectContent>
                </Select>
              </div>
            </div>
            <div>
              <Label>Data e hora</Label>
              <Input type="datetime-local" value={form.scheduled_at} onChange={(e) => setForm((f) => ({ ...f, scheduled_at: e.target.value }))} />
            </div>
            <div>
              <Label>Local</Label>
              <Input value={form.location} onChange={(e) => setForm((f) => ({ ...f, location: e.target.value }))} />
            </div>
            <div>
              <Label>Descrição</Label>
              <Textarea value={form.description} onChange={(e) => setForm((f) => ({ ...f, description: e.target.value }))} />
            </div>
          </div>
          <DialogFooter>
            <Button variant="outline" onClick={() => setDialogOpen(false)}>Cancelar</Button>
            <Button
              onClick={() => createMutation.mutate()}
              loading={createMutation.isPending}
              disabled={!form.title || !form.scheduled_at}
            >
              Agendar
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </div>
  )
}
