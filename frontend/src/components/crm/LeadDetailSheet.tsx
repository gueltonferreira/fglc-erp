import { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Bell, Calendar, MessageSquare, UserCheck } from 'lucide-react'
import { formatDateTime } from '@/lib/locale'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import {
  Dialog,
  DialogContent,
  DialogHeader,
  DialogTitle,
} from '@/components/ui/dialog'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { Separator } from '@/components/ui/separator'
import { Textarea } from '@/components/ui/textarea'
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from '@/components/ui/select'
import { Can } from '@/components/auth/Can'
import { notify } from '@/lib/notify'
import { formatNumber } from '@/lib/utils'
import { contactService, followUpService, leadService, reminderService } from '@/services/crm'
import {
  CONTACT_TYPE_LABELS,
  LEAD_ORIGIN_LABELS,
  LEAD_STATUS_LABELS,
  type Lead,
} from '@/types/crm'
import { PERMISSIONS } from '@/types/auth'
import { useAuth } from '@/contexts/AuthContext'
import { useNavigate } from 'react-router-dom'
import { workflowService } from '@/services/workflow'

type Tab = 'contacts' | 'followups' | 'reminders'

interface LeadDetailSheetProps {
  lead: Lead | null
  open: boolean
  onOpenChange: (open: boolean) => void
}

export function LeadDetailSheet({ lead, open, onOpenChange }: LeadDetailSheetProps) {
  const navigate = useNavigate()
  const { user } = useAuth()
  const queryClient = useQueryClient()
  const [tab, setTab] = useState<Tab>('contacts')
  const [contactForm, setContactForm] = useState({ contact_type: 'call', subject: '', notes: '' })
  const [followUpForm, setFollowUpForm] = useState({ title: '', description: '', due_at: '' })
  const [reminderForm, setReminderForm] = useState({ title: '', message: '', remind_at: '' })

  const { data: contacts = [] } = useQuery({
    queryKey: ['crm', 'contacts', lead?.id],
    queryFn: () => contactService.listByLead(lead!.id),
    enabled: !!lead && open,
  })

  const { data: followUps } = useQuery({
    queryKey: ['crm', 'follow-ups', lead?.id],
    queryFn: () => followUpService.list({ lead_id: lead!.id, limit: 50 }),
    enabled: !!lead && open,
  })

  const { data: saleWorkflow } = useQuery({
    queryKey: ['workflow', 'sales', 'lead', lead?.id],
    queryFn: () => workflowService.getByLead(lead!.id),
    enabled: !!lead && open,
    retry: false,
  })

  const convertMutation = useMutation({
    mutationFn: () => leadService.convert(lead!.id),
    onSuccess: (data) => {
      queryClient.invalidateQueries({ queryKey: ['crm'] })
      queryClient.invalidateQueries({ queryKey: ['clients'] })
      notify.success(`Cliente ${data.client_number} criado com sucesso`)
      onOpenChange(false)
    },
    onError: () => notify.error('Não foi possível converter o lead'),
  })

  const startWorkflowMutation = useMutation({
    mutationFn: () => workflowService.start({ lead_id: lead!.id }),
    onSuccess: (wf) => {
      queryClient.invalidateQueries({ queryKey: ['workflow'] })
      navigate(`/sales/${wf.id}`)
      onOpenChange(false)
    },
    onError: () => notify.error('Não foi possível iniciar o negócio'),
  })

  const contactMutation = useMutation({
    mutationFn: () =>
      contactService.create({
        lead_id: lead!.id,
        contact_type: contactForm.contact_type,
        subject: contactForm.subject,
        notes: contactForm.notes || undefined,
        contacted_at: new Date().toISOString(),
      }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['crm', 'contacts', lead?.id] })
      setContactForm({ contact_type: 'call', subject: '', notes: '' })
      notify.success('Contacto registado')
    },
    onError: () => notify.error('Erro ao registar contacto'),
  })

  const followUpMutation = useMutation({
    mutationFn: () =>
      followUpService.create({
        lead_id: lead!.id,
        title: followUpForm.title,
        description: followUpForm.description || undefined,
        due_at: new Date(followUpForm.due_at).toISOString(),
      }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['crm', 'follow-ups'] })
      queryClient.invalidateQueries({ queryKey: ['crm', 'reminders'] })
      setFollowUpForm({ title: '', description: '', due_at: '' })
      notify.success('Follow-up criado com lembrete')
    },
    onError: () => notify.error('Erro ao criar follow-up'),
  })

  const reminderMutation = useMutation({
    mutationFn: () =>
      reminderService.create({
        lead_id: lead!.id,
        title: reminderForm.title,
        message: reminderForm.message || undefined,
        remind_at: new Date(reminderForm.remind_at).toISOString(),
        user_id: user!.id,
      }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['crm', 'reminders'] })
      setReminderForm({ title: '', message: '', remind_at: '' })
      notify.success('Lembrete criado')
    },
    onError: () => notify.error('Erro ao criar lembrete'),
  })

  if (!lead) return null

  const tabs: { id: Tab; label: string; icon: typeof MessageSquare }[] = [
    { id: 'contacts', label: 'Contactos', icon: MessageSquare },
    { id: 'followups', label: 'Follow-ups', icon: Calendar },
    { id: 'reminders', label: 'Lembretes', icon: Bell },
  ]

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="max-h-[90vh] max-w-2xl overflow-y-auto">
        <DialogHeader>
          <DialogTitle className="flex items-center gap-2">
            {lead.full_name}
            <Badge variant="secondary">{LEAD_STATUS_LABELS[lead.status]}</Badge>
          </DialogTitle>
          <p className="text-sm text-muted-foreground">{lead.lead_number}</p>
        </DialogHeader>

        <div className="grid grid-cols-2 gap-3 text-sm">
          <div><span className="text-muted-foreground">Origem:</span> {LEAD_ORIGIN_LABELS[lead.origin]}</div>
          <div><span className="text-muted-foreground">Orçamento:</span> {lead.budget ? `${formatNumber(Number(lead.budget))} MT` : '—'}</div>
          <div><span className="text-muted-foreground">Telefone:</span> {lead.phone ?? '—'}</div>
          <div><span className="text-muted-foreground">E-mail:</span> {lead.email ?? '—'}</div>
          {lead.interest && <div className="col-span-2"><span className="text-muted-foreground">Interesse:</span> {lead.interest}</div>}
          {lead.client_number && (
            <div className="col-span-2 flex items-center gap-2 text-green-600">
              <UserCheck className="h-4 w-4" />
              Cliente: {lead.client_number}
            </div>
          )}
        </div>

        {lead.status !== 'converted' && (
          <Can permission={PERMISSIONS.LEADS_CONVERT}>
            <Button
              size="sm"
              onClick={() => convertMutation.mutate()}
              loading={convertMutation.isPending}
              className="w-full"
            >
              Converter em Cliente
            </Button>
          </Can>
        )}

        <Can permission={PERMISSIONS.WORKFLOW_SALES_VIEW}>
          <div className="rounded-lg border p-4">
            {saleWorkflow ? (
              <Button
                className="w-full"
                onClick={() => {
                  navigate(`/sales/${saleWorkflow.id}`)
                  onOpenChange(false)
                }}
              >
                Abrir Workflow do Negócio ({saleWorkflow.reference_number})
              </Button>
            ) : (
              <Can permission={PERMISSIONS.WORKFLOW_SALES_CREATE}>
                <Button
                  className="w-full"
                  loading={startWorkflowMutation.isPending}
                  onClick={() => startWorkflowMutation.mutate()}
                >
                  Iniciar Negócio
                </Button>
              </Can>
            )}
          </div>
        </Can>

        <Separator />

        <div className="flex gap-1">
          {tabs.map((t) => (
            <Button
              key={t.id}
              variant={tab === t.id ? 'default' : 'ghost'}
              size="sm"
              onClick={() => setTab(t.id)}
              className="gap-1.5"
            >
              <t.icon className="h-3.5 w-3.5" />
              {t.label}
            </Button>
          ))}
        </div>

        {tab === 'contacts' && (
          <div className="space-y-4">
            <Can permission={PERMISSIONS.CRM_CONTACTS_CREATE}>
              <div className="space-y-3 rounded-lg border p-3">
                <p className="text-sm font-medium">Novo contacto</p>
                <Select value={contactForm.contact_type} onValueChange={(v) => setContactForm((f) => ({ ...f, contact_type: v }))}>
                  <SelectTrigger><SelectValue /></SelectTrigger>
                  <SelectContent>
                    {Object.entries(CONTACT_TYPE_LABELS).map(([k, v]) => (
                      <SelectItem key={k} value={k}>{v}</SelectItem>
                    ))}
                  </SelectContent>
                </Select>
                <Input placeholder="Assunto" value={contactForm.subject} onChange={(e) => setContactForm((f) => ({ ...f, subject: e.target.value }))} />
                <Textarea placeholder="Notas" value={contactForm.notes} onChange={(e) => setContactForm((f) => ({ ...f, notes: e.target.value }))} />
                <Button size="sm" onClick={() => contactMutation.mutate()} loading={contactMutation.isPending} disabled={!contactForm.subject}>
                  Registar contacto
                </Button>
              </div>
            </Can>
            <div className="space-y-2">
              {contacts.length === 0 && <p className="text-sm text-muted-foreground">Sem contactos registados.</p>}
              {contacts.map((c) => (
                <div key={c.id} className="rounded-lg border p-3 text-sm">
                  <div className="flex justify-between">
                    <span className="font-medium">{c.subject}</span>
                    <Badge variant="outline">{CONTACT_TYPE_LABELS[c.contact_type]}</Badge>
                  </div>
                  <p className="text-xs text-muted-foreground">
                    {formatDateTime(c.contacted_at)} · {c.created_by_name}
                  </p>
                  {c.notes && <p className="mt-1 text-muted-foreground">{c.notes}</p>}
                </div>
              ))}
            </div>
          </div>
        )}

        {tab === 'followups' && (
          <div className="space-y-4">
            <Can permission={PERMISSIONS.CRM_FOLLOW_UPS_MANAGE}>
              <div className="space-y-3 rounded-lg border p-3">
                <p className="text-sm font-medium">Novo follow-up</p>
                <Input placeholder="Título" value={followUpForm.title} onChange={(e) => setFollowUpForm((f) => ({ ...f, title: e.target.value }))} />
                <Textarea placeholder="Descrição" value={followUpForm.description} onChange={(e) => setFollowUpForm((f) => ({ ...f, description: e.target.value }))} />
                <div>
                  <Label className="text-xs">Data limite</Label>
                  <Input type="datetime-local" value={followUpForm.due_at} onChange={(e) => setFollowUpForm((f) => ({ ...f, due_at: e.target.value }))} />
                </div>
                <Button size="sm" onClick={() => followUpMutation.mutate()} loading={followUpMutation.isPending} disabled={!followUpForm.title || !followUpForm.due_at}>
                  Criar follow-up
                </Button>
              </div>
            </Can>
            <div className="space-y-2">
              {(followUps?.items ?? []).map((fu) => (
                <div key={fu.id} className="rounded-lg border p-3 text-sm">
                  <div className="flex justify-between">
                    <span className="font-medium">{fu.title}</span>
                    <Badge variant={fu.status === 'completed' ? 'success' : 'warning'}>{fu.status}</Badge>
                  </div>
                  <p className="text-xs text-muted-foreground">
                    Até {formatDateTime(fu.due_at)}
                  </p>
                  {fu.description && <p className="mt-1 text-muted-foreground">{fu.description}</p>}
                </div>
              ))}
            </div>
          </div>
        )}

        {tab === 'reminders' && (
          <div className="space-y-4">
            <Can permission={PERMISSIONS.CRM_REMINDERS_MANAGE}>
              <div className="space-y-3 rounded-lg border p-3">
                <p className="text-sm font-medium">Novo lembrete</p>
                <Input placeholder="Título" value={reminderForm.title} onChange={(e) => setReminderForm((f) => ({ ...f, title: e.target.value }))} />
                <Textarea placeholder="Mensagem" value={reminderForm.message} onChange={(e) => setReminderForm((f) => ({ ...f, message: e.target.value }))} />
                <Input type="datetime-local" value={reminderForm.remind_at} onChange={(e) => setReminderForm((f) => ({ ...f, remind_at: e.target.value }))} />
                <Button size="sm" onClick={() => reminderMutation.mutate()} loading={reminderMutation.isPending} disabled={!reminderForm.title || !reminderForm.remind_at}>
                  Criar lembrete
                </Button>
              </div>
            </Can>
          </div>
        )}
      </DialogContent>
    </Dialog>
  )
}
