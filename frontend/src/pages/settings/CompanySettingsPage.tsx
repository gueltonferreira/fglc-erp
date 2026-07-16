import { useEffect, useState, type ReactNode } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { isAxiosError } from 'axios'
import {
  Building2,
  CreditCard,
  FileText,
  Globe,
  Landmark,
  Mail,
  MapPin,
  MessageCircle,
  Palette,
  Phone,
  Save,
  Shield,
  Trash2,
  Plus,
  Database,
  Hash,
  ClipboardCheck,
} from 'lucide-react'
import type { LucideIcon } from 'lucide-react'
import { Can } from '@/components/auth/Can'
import { PageHeader } from '@/components/common/PageHeader'
import { PageState } from '@/components/common/PageState'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { Switch } from '@/components/ui/switch'
import { Textarea } from '@/components/ui/textarea'
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from '@/components/ui/select'
import { usePermission } from '@/hooks/usePermission'
import { notify } from '@/lib/notify'
import { formatFastApiDetail } from '@/lib/api-error'
import {
  companySettingsService,
  type BankAccount,
  type CompanySettings,
  type CompanySettingsUpdate,
  type DocumentNumberingRule,
} from '@/services/companySettings'
import { PERMISSIONS } from '@/types/auth'

type SettingsTab =
  | 'empresa'
  | 'branding'
  | 'morada'
  | 'contactos'
  | 'banca'
  | 'financeiro'
  | 'numeracao'
  | 'contratos'
  | 'email'
  | 'whatsapp'
  | 'maps'
  | 'aprovacoes'
  | 'backup'
  | 'seguranca'

interface TabDef {
  id: SettingsTab
  label: string
  icon: LucideIcon
}

const TABS: TabDef[] = [
  { id: 'empresa', label: 'Empresa', icon: Building2 },
  { id: 'branding', label: 'Branding', icon: Palette },
  { id: 'morada', label: 'Morada', icon: MapPin },
  { id: 'contactos', label: 'Contactos', icon: Phone },
  { id: 'banca', label: 'Banca', icon: Landmark },
  { id: 'financeiro', label: 'Financeiro', icon: CreditCard },
  { id: 'numeracao', label: 'Numeração', icon: Hash },
  { id: 'contratos', label: 'Contratos', icon: FileText },
  { id: 'email', label: 'Email', icon: Mail },
  { id: 'whatsapp', label: 'WhatsApp', icon: MessageCircle },
  { id: 'maps', label: 'Google Maps', icon: Globe },
  { id: 'aprovacoes', label: 'Aprovações', icon: ClipboardCheck },
  { id: 'backup', label: 'Backup', icon: Database },
  { id: 'seguranca', label: 'Segurança', icon: Shield },
]

const DOCUMENT_TYPES: Record<string, string> = {
  client: 'Clientes',
  contract: 'Contratos',
  receipt: 'Recibos',
  payment: 'Pagamentos',
  reservation: 'Reservas',
  approval: 'Aprovações',
  post_sale_receipt: 'Recibos Pós-Venda',
}

const emptyBankAccount = (): BankAccount => ({
  bank_name: '',
  account_name: '',
  account_number: '',
  iban: '',
  swift: '',
  currency: 'MZN',
  is_default: false,
})

function settingsToForm(data: CompanySettings): CompanySettingsUpdate {
  return {
    legal_name: data.legal_name,
    trade_name: data.trade_name,
    nuit: data.nuit ?? '',
    commercial_registry: data.commercial_registry ?? '',
    industry: data.industry ?? '',
    founded_year: data.founded_year,
    description: data.description ?? '',
    logo_url: data.logo_url ?? '',
    favicon_url: data.favicon_url ?? '',
    primary_color: data.primary_color,
    secondary_color: data.secondary_color,
    accent_color: data.accent_color ?? '',
    address_line1: data.address_line1 ?? '',
    address_line2: data.address_line2 ?? '',
    city: data.city ?? '',
    province: data.province ?? '',
    postal_code: data.postal_code ?? '',
    country: data.country,
    phone: data.phone ?? '',
    mobile: data.mobile ?? '',
    email: data.email ?? '',
    support_email: data.support_email ?? '',
    website: data.website ?? '',
    banking: Array.isArray(data.banking) ? data.banking : [],
    financial_defaults: data.financial_defaults,
    document_numbering: data.document_numbering,
    contract_templates: data.contract_templates,
    email_config: data.email_config,
    whatsapp_config: data.whatsapp_config,
    google_maps_config: data.google_maps_config,
    approval_defaults: data.approval_defaults,
    backup_settings: data.backup_settings,
    security_settings: data.security_settings,
  }
}

function FieldRow({
  label,
  htmlFor,
  children,
  className,
}: {
  label: string
  htmlFor?: string
  children: ReactNode
  className?: string
}) {
  return (
    <div className={`space-y-2 ${className ?? ''}`}>
      <Label htmlFor={htmlFor}>{label}</Label>
      {children}
    </div>
  )
}

export function CompanySettingsPage() {
  const queryClient = useQueryClient()
  const { hasPermission } = usePermission()
  const canManage = hasPermission(PERMISSIONS.SETTINGS_MANAGE)
  const [tab, setTab] = useState<SettingsTab>('empresa')
  const [form, setForm] = useState<CompanySettingsUpdate | null>(null)

  const { data, isLoading, isError, refetch } = useQuery({
    queryKey: ['company-settings'],
    queryFn: () => companySettingsService.get(),
  })

  useEffect(() => {
    if (data) {
      setForm(settingsToForm(data))
    }
  }, [data])

  const saveMutation = useMutation({
    mutationFn: (payload: CompanySettingsUpdate) => companySettingsService.update(payload),
    onSuccess: (updated) => {
      queryClient.setQueryData(['company-settings'], updated)
      setForm(settingsToForm(updated))
      queryClient.invalidateQueries({ queryKey: ['company-branding-public'] })
      notify.success('Configuração guardada')
    },
    onError: (err) => {
      const detail = isAxiosError(err) ? formatFastApiDetail(err.response?.data) : undefined
      notify.error('Não foi possível guardar', detail)
    },
  })

  const updateScalar = <K extends keyof CompanySettingsUpdate>(key: K, value: CompanySettingsUpdate[K]) => {
    setForm((prev) => (prev ? { ...prev, [key]: value } : prev))
  }

  const updateNested = <S extends keyof CompanySettingsUpdate>(
    section: S,
    patch: Partial<NonNullable<CompanySettingsUpdate[S]>>,
  ) => {
    setForm((prev) => {
      if (!prev) return prev
      const current = (prev[section] ?? {}) as Record<string, unknown>
      return { ...prev, [section]: { ...current, ...patch } }
    })
  }

  const updateDocumentRule = (docType: string, patch: Partial<DocumentNumberingRule>) => {
    setForm((prev) => {
      if (!prev) return prev
      const rules = { ...(prev.document_numbering ?? {}) }
      rules[docType] = { ...rules[docType], ...patch }
      return { ...prev, document_numbering: rules }
    })
  }

  const addBankAccount = () => {
    setForm((prev) => {
      if (!prev) return prev
      const accounts = [...(prev.banking ?? []), emptyBankAccount()]
      return { ...prev, banking: accounts }
    })
  }

  const removeBankAccount = (index: number) => {
    setForm((prev) => {
      if (!prev) return prev
      const accounts = [...(prev.banking ?? [])]
      accounts.splice(index, 1)
      return { ...prev, banking: accounts }
    })
  }

  const updateBankAccount = (index: number, patch: Partial<BankAccount>) => {
    setForm((prev) => {
      if (!prev) return prev
      const accounts = [...(prev.banking ?? [])]
      accounts[index] = { ...accounts[index], ...patch }
      if (patch.is_default) {
        accounts.forEach((a, i) => {
          if (i !== index) a.is_default = false
        })
      }
      return { ...prev, banking: accounts }
    })
  }

  const handleSave = () => {
    if (!form || !canManage) return
    saveMutation.mutate(form)
  }

  const disabled = !canManage

  return (
    <div className="space-y-6">
      <PageHeader
        title="Configuração da Empresa"
        description="Dados legais, branding, integrações e parâmetros operacionais."
        actions={
          <Can permission={PERMISSIONS.SETTINGS_MANAGE}>
            <Button onClick={handleSave} loading={saveMutation.isPending} className="gap-2">
              <Save className="h-4 w-4" />
              Guardar
            </Button>
          </Can>
        }
      />

      <div className="flex flex-wrap gap-1 rounded-lg border bg-muted/30 p-1">
        {TABS.map((t) => (
          <Button
            key={t.id}
            variant={tab === t.id ? 'default' : 'ghost'}
            size="sm"
            onClick={() => setTab(t.id)}
            className="gap-1.5"
          >
            <t.icon className="h-3.5 w-3.5" />
            <span className="hidden sm:inline">{t.label}</span>
          </Button>
        ))}
      </div>

      <PageState loading={isLoading} error={isError} onRetry={() => refetch()} skeleton="detail">
        {form && (
          <Card>
            <CardHeader>
              <CardTitle>{TABS.find((t) => t.id === tab)?.label}</CardTitle>
              <CardDescription>
                {canManage
                  ? 'Edite os campos e clique em Guardar para aplicar as alterações.'
                  : 'Modo de consulta — sem permissão para editar.'}
              </CardDescription>
            </CardHeader>
            <CardContent className="space-y-6">
              {tab === 'empresa' && (
                <div className="grid gap-4 sm:grid-cols-2">
                  <FieldRow label="Nome legal" htmlFor="legal_name">
                    <Input
                      id="legal_name"
                      value={form.legal_name ?? ''}
                      onChange={(e) => updateScalar('legal_name', e.target.value)}
                      disabled={disabled}
                    />
                  </FieldRow>
                  <FieldRow label="Nome comercial" htmlFor="trade_name">
                    <Input
                      id="trade_name"
                      value={form.trade_name ?? ''}
                      onChange={(e) => updateScalar('trade_name', e.target.value)}
                      disabled={disabled}
                    />
                  </FieldRow>
                  <FieldRow label="NUIT" htmlFor="nuit">
                    <Input
                      id="nuit"
                      value={form.nuit ?? ''}
                      onChange={(e) => updateScalar('nuit', e.target.value)}
                      disabled={disabled}
                      placeholder="9–20 dígitos"
                    />
                  </FieldRow>
                  <FieldRow label="Registo comercial" htmlFor="commercial_registry">
                    <Input
                      id="commercial_registry"
                      value={form.commercial_registry ?? ''}
                      onChange={(e) => updateScalar('commercial_registry', e.target.value)}
                      disabled={disabled}
                    />
                  </FieldRow>
                  <FieldRow label="Sector" htmlFor="industry">
                    <Input
                      id="industry"
                      value={form.industry ?? ''}
                      onChange={(e) => updateScalar('industry', e.target.value)}
                      disabled={disabled}
                    />
                  </FieldRow>
                  <FieldRow label="Ano de fundação" htmlFor="founded_year">
                    <Input
                      id="founded_year"
                      type="number"
                      value={form.founded_year ?? ''}
                      onChange={(e) =>
                        updateScalar('founded_year', e.target.value ? Number(e.target.value) : null)
                      }
                      disabled={disabled}
                    />
                  </FieldRow>
                  <FieldRow label="Descrição" className="sm:col-span-2">
                    <Textarea
                      value={form.description ?? ''}
                      onChange={(e) => updateScalar('description', e.target.value)}
                      disabled={disabled}
                      rows={4}
                    />
                  </FieldRow>
                </div>
              )}

              {tab === 'branding' && (
                <div className="grid gap-4 sm:grid-cols-2">
                  <FieldRow label="URL do logótipo" htmlFor="logo_url">
                    <Input
                      id="logo_url"
                      value={form.logo_url ?? ''}
                      onChange={(e) => updateScalar('logo_url', e.target.value)}
                      disabled={disabled}
                      placeholder="https://..."
                    />
                  </FieldRow>
                  <FieldRow label="URL do favicon" htmlFor="favicon_url">
                    <Input
                      id="favicon_url"
                      value={form.favicon_url ?? ''}
                      onChange={(e) => updateScalar('favicon_url', e.target.value)}
                      disabled={disabled}
                    />
                  </FieldRow>
                  <FieldRow label="Cor primária" htmlFor="primary_color">
                    <div className="flex gap-2">
                      <Input
                        id="primary_color"
                        type="color"
                        value={form.primary_color ?? '#1B4D3E'}
                        onChange={(e) => updateScalar('primary_color', e.target.value)}
                        disabled={disabled}
                        className="h-10 w-14 cursor-pointer p-1"
                      />
                      <Input
                        value={form.primary_color ?? ''}
                        onChange={(e) => updateScalar('primary_color', e.target.value)}
                        disabled={disabled}
                      />
                    </div>
                  </FieldRow>
                  <FieldRow label="Cor secundária" htmlFor="secondary_color">
                    <div className="flex gap-2">
                      <Input
                        id="secondary_color"
                        type="color"
                        value={form.secondary_color ?? '#C4A35A'}
                        onChange={(e) => updateScalar('secondary_color', e.target.value)}
                        disabled={disabled}
                        className="h-10 w-14 cursor-pointer p-1"
                      />
                      <Input
                        value={form.secondary_color ?? ''}
                        onChange={(e) => updateScalar('secondary_color', e.target.value)}
                        disabled={disabled}
                      />
                    </div>
                  </FieldRow>
                  <FieldRow label="Cor de destaque" htmlFor="accent_color">
                    <div className="flex gap-2">
                      <Input
                        id="accent_color"
                        type="color"
                        value={form.accent_color || '#3B82F6'}
                        onChange={(e) => updateScalar('accent_color', e.target.value)}
                        disabled={disabled}
                        className="h-10 w-14 cursor-pointer p-1"
                      />
                      <Input
                        value={form.accent_color ?? ''}
                        onChange={(e) => updateScalar('accent_color', e.target.value)}
                        disabled={disabled}
                      />
                    </div>
                  </FieldRow>
                </div>
              )}

              {tab === 'morada' && (
                <div className="grid gap-4 sm:grid-cols-2">
                  <FieldRow label="Linha 1" htmlFor="address_line1" className="sm:col-span-2">
                    <Input
                      id="address_line1"
                      value={form.address_line1 ?? ''}
                      onChange={(e) => updateScalar('address_line1', e.target.value)}
                      disabled={disabled}
                    />
                  </FieldRow>
                  <FieldRow label="Linha 2" htmlFor="address_line2" className="sm:col-span-2">
                    <Input
                      id="address_line2"
                      value={form.address_line2 ?? ''}
                      onChange={(e) => updateScalar('address_line2', e.target.value)}
                      disabled={disabled}
                    />
                  </FieldRow>
                  <FieldRow label="Cidade" htmlFor="city">
                    <Input
                      id="city"
                      value={form.city ?? ''}
                      onChange={(e) => updateScalar('city', e.target.value)}
                      disabled={disabled}
                    />
                  </FieldRow>
                  <FieldRow label="Província" htmlFor="province">
                    <Input
                      id="province"
                      value={form.province ?? ''}
                      onChange={(e) => updateScalar('province', e.target.value)}
                      disabled={disabled}
                    />
                  </FieldRow>
                  <FieldRow label="Código postal" htmlFor="postal_code">
                    <Input
                      id="postal_code"
                      value={form.postal_code ?? ''}
                      onChange={(e) => updateScalar('postal_code', e.target.value)}
                      disabled={disabled}
                    />
                  </FieldRow>
                  <FieldRow label="País (ISO)" htmlFor="country">
                    <Input
                      id="country"
                      value={form.country ?? 'MZ'}
                      onChange={(e) => updateScalar('country', e.target.value.toUpperCase())}
                      disabled={disabled}
                      maxLength={2}
                    />
                  </FieldRow>
                </div>
              )}

              {tab === 'contactos' && (
                <div className="grid gap-4 sm:grid-cols-2">
                  <FieldRow label="Telefone" htmlFor="phone">
                    <Input
                      id="phone"
                      value={form.phone ?? ''}
                      onChange={(e) => updateScalar('phone', e.target.value)}
                      disabled={disabled}
                    />
                  </FieldRow>
                  <FieldRow label="Telemóvel" htmlFor="mobile">
                    <Input
                      id="mobile"
                      value={form.mobile ?? ''}
                      onChange={(e) => updateScalar('mobile', e.target.value)}
                      disabled={disabled}
                    />
                  </FieldRow>
                  <FieldRow label="E-mail" htmlFor="email">
                    <Input
                      id="email"
                      type="email"
                      value={form.email ?? ''}
                      onChange={(e) => updateScalar('email', e.target.value)}
                      disabled={disabled}
                    />
                  </FieldRow>
                  <FieldRow label="E-mail de suporte" htmlFor="support_email">
                    <Input
                      id="support_email"
                      type="email"
                      value={form.support_email ?? ''}
                      onChange={(e) => updateScalar('support_email', e.target.value)}
                      disabled={disabled}
                    />
                  </FieldRow>
                  <FieldRow label="Website" htmlFor="website" className="sm:col-span-2">
                    <Input
                      id="website"
                      value={form.website ?? ''}
                      onChange={(e) => updateScalar('website', e.target.value)}
                      disabled={disabled}
                      placeholder="https://..."
                    />
                  </FieldRow>
                </div>
              )}

              {tab === 'banca' && (
                <div className="space-y-4">
                  {(form.banking ?? []).map((account, index) => (
                    <div key={index} className="space-y-4 rounded-lg border p-4">
                      <div className="flex items-center justify-between">
                        <p className="text-sm font-medium">Conta {index + 1}</p>
                        <Can permission={PERMISSIONS.SETTINGS_MANAGE}>
                          <Button
                            variant="ghost"
                            size="sm"
                            onClick={() => removeBankAccount(index)}
                            className="text-destructive"
                          >
                            <Trash2 className="h-4 w-4" />
                          </Button>
                        </Can>
                      </div>
                      <div className="grid gap-4 sm:grid-cols-2">
                        <FieldRow label="Banco">
                          <Input
                            value={account.bank_name}
                            onChange={(e) => updateBankAccount(index, { bank_name: e.target.value })}
                            disabled={disabled}
                          />
                        </FieldRow>
                        <FieldRow label="Titular">
                          <Input
                            value={account.account_name ?? ''}
                            onChange={(e) => updateBankAccount(index, { account_name: e.target.value })}
                            disabled={disabled}
                          />
                        </FieldRow>
                        <FieldRow label="Número da conta">
                          <Input
                            value={account.account_number}
                            onChange={(e) => updateBankAccount(index, { account_number: e.target.value })}
                            disabled={disabled}
                          />
                        </FieldRow>
                        <FieldRow label="IBAN">
                          <Input
                            value={account.iban ?? ''}
                            onChange={(e) => updateBankAccount(index, { iban: e.target.value })}
                            disabled={disabled}
                          />
                        </FieldRow>
                        <FieldRow label="SWIFT">
                          <Input
                            value={account.swift ?? ''}
                            onChange={(e) => updateBankAccount(index, { swift: e.target.value })}
                            disabled={disabled}
                          />
                        </FieldRow>
                        <FieldRow label="Moeda">
                          <Input
                            value={account.currency}
                            onChange={(e) => updateBankAccount(index, { currency: e.target.value.toUpperCase() })}
                            disabled={disabled}
                            maxLength={3}
                          />
                        </FieldRow>
                        <div className="flex items-center gap-2 sm:col-span-2">
                          <Switch
                            checked={account.is_default}
                            onCheckedChange={(checked) => updateBankAccount(index, { is_default: checked })}
                            disabled={disabled}
                          />
                          <Label>Conta padrão</Label>
                        </div>
                      </div>
                    </div>
                  ))}
                  <Can permission={PERMISSIONS.SETTINGS_MANAGE}>
                    <Button variant="outline" onClick={addBankAccount} className="gap-2">
                      <Plus className="h-4 w-4" />
                      Adicionar conta
                    </Button>
                  </Can>
                </div>
              )}

              {tab === 'financeiro' && form.financial_defaults && (
                <div className="grid gap-4 sm:grid-cols-2">
                  <FieldRow label="Código da moeda">
                    <Input
                      value={form.financial_defaults.currency_code}
                      onChange={(e) => updateNested('financial_defaults', { currency_code: e.target.value })}
                      disabled={disabled}
                      maxLength={3}
                    />
                  </FieldRow>
                  <FieldRow label="Símbolo">
                    <Input
                      value={form.financial_defaults.currency_symbol}
                      onChange={(e) => updateNested('financial_defaults', { currency_symbol: e.target.value })}
                      disabled={disabled}
                    />
                  </FieldRow>
                  <FieldRow label="Taxa de penalização (0–1)">
                    <Input
                      type="number"
                      step="0.01"
                      value={form.financial_defaults.late_penalty_rate}
                      onChange={(e) =>
                        updateNested('financial_defaults', { late_penalty_rate: Number(e.target.value) })
                      }
                      disabled={disabled}
                    />
                  </FieldRow>
                  <FieldRow label="Tipo de juros">
                    <Select
                      value={form.financial_defaults.interest_type}
                      onValueChange={(v) => updateNested('financial_defaults', { interest_type: v })}
                      disabled={disabled}
                    >
                      <SelectTrigger><SelectValue /></SelectTrigger>
                      <SelectContent>
                        <SelectItem value="none">Nenhum</SelectItem>
                        <SelectItem value="simple">Simples</SelectItem>
                        <SelectItem value="compound">Composto</SelectItem>
                      </SelectContent>
                    </Select>
                  </FieldRow>
                  <FieldRow label="Prestações mínimas (meses)">
                    <Input
                      type="number"
                      value={form.financial_defaults.min_installment_months}
                      onChange={(e) =>
                        updateNested('financial_defaults', { min_installment_months: Number(e.target.value) })
                      }
                      disabled={disabled}
                    />
                  </FieldRow>
                  <FieldRow label="Prestações máximas (meses)">
                    <Input
                      type="number"
                      value={form.financial_defaults.max_installment_months}
                      onChange={(e) =>
                        updateNested('financial_defaults', { max_installment_months: Number(e.target.value) })
                      }
                      disabled={disabled}
                    />
                  </FieldRow>
                  <FieldRow label="Alerta de reserva (dias)">
                    <Input
                      type="number"
                      value={form.financial_defaults.reservation_alert_days}
                      onChange={(e) =>
                        updateNested('financial_defaults', { reservation_alert_days: Number(e.target.value) })
                      }
                      disabled={disabled}
                    />
                  </FieldRow>
                </div>
              )}

              {tab === 'numeracao' && form.document_numbering && (
                <div className="space-y-4">
                  {Object.entries(DOCUMENT_TYPES).map(([key, label]) => {
                    const rule = form.document_numbering?.[key] ?? {
                      prefix: '',
                      include_year: false,
                      padding: 4,
                    }
                    return (
                      <div key={key} className="grid gap-4 rounded-lg border p-4 sm:grid-cols-4">
                        <p className="text-sm font-medium sm:col-span-4">{label}</p>
                        <FieldRow label="Prefixo">
                          <Input
                            value={rule.prefix}
                            onChange={(e) => updateDocumentRule(key, { prefix: e.target.value })}
                            disabled={disabled}
                          />
                        </FieldRow>
                        <FieldRow label="Padding">
                          <Input
                            type="number"
                            value={rule.padding}
                            onChange={(e) => updateDocumentRule(key, { padding: Number(e.target.value) })}
                            disabled={disabled}
                          />
                        </FieldRow>
                        <div className="flex items-center gap-2 sm:col-span-2">
                          <Switch
                            checked={rule.include_year}
                            onCheckedChange={(checked) => updateDocumentRule(key, { include_year: checked })}
                            disabled={disabled}
                          />
                          <Label>Incluir ano</Label>
                        </div>
                      </div>
                    )
                  })}
                </div>
              )}

              {tab === 'contratos' && form.contract_templates && (
                <div className="space-y-4">
                  <FieldRow label="Cabeçalho HTML">
                    <Textarea
                      value={form.contract_templates.header_html}
                      onChange={(e) => updateNested('contract_templates', { header_html: e.target.value })}
                      disabled={disabled}
                      rows={3}
                    />
                  </FieldRow>
                  <FieldRow label="Rodapé HTML">
                    <Textarea
                      value={form.contract_templates.footer_html}
                      onChange={(e) => updateNested('contract_templates', { footer_html: e.target.value })}
                      disabled={disabled}
                      rows={3}
                    />
                  </FieldRow>
                  <FieldRow label="Corpo padrão">
                    <Textarea
                      value={form.contract_templates.default_body}
                      onChange={(e) => updateNested('contract_templates', { default_body: e.target.value })}
                      disabled={disabled}
                      rows={5}
                    />
                  </FieldRow>
                </div>
              )}

              {tab === 'email' && form.email_config && (
                <div className="grid gap-4 sm:grid-cols-2">
                  <div className="flex items-center gap-2 sm:col-span-2">
                    <Switch
                      checked={form.email_config.enabled}
                      onCheckedChange={(checked) => updateNested('email_config', { enabled: checked })}
                      disabled={disabled}
                    />
                    <Label>SMTP activo</Label>
                  </div>
                  <FieldRow label="Servidor">
                    <Input
                      value={form.email_config.host}
                      onChange={(e) => updateNested('email_config', { host: e.target.value })}
                      disabled={disabled}
                    />
                  </FieldRow>
                  <FieldRow label="Porta">
                    <Input
                      type="number"
                      value={form.email_config.port}
                      onChange={(e) => updateNested('email_config', { port: Number(e.target.value) })}
                      disabled={disabled}
                    />
                  </FieldRow>
                  <FieldRow label="Utilizador">
                    <Input
                      value={form.email_config.username}
                      onChange={(e) => updateNested('email_config', { username: e.target.value })}
                      disabled={disabled}
                    />
                  </FieldRow>
                  <FieldRow label="Palavra-passe">
                    <Input
                      type="password"
                      value={form.email_config.password}
                      onChange={(e) => updateNested('email_config', { password: e.target.value })}
                      disabled={disabled}
                      placeholder={form.email_config.password_configured ? '********' : 'Não configurada'}
                    />
                  </FieldRow>
                  <FieldRow label="Remetente (e-mail)">
                    <Input
                      value={form.email_config.from_email}
                      onChange={(e) => updateNested('email_config', { from_email: e.target.value })}
                      disabled={disabled}
                    />
                  </FieldRow>
                  <FieldRow label="Remetente (nome)">
                    <Input
                      value={form.email_config.from_name}
                      onChange={(e) => updateNested('email_config', { from_name: e.target.value })}
                      disabled={disabled}
                    />
                  </FieldRow>
                  <div className="flex items-center gap-2">
                    <Switch
                      checked={form.email_config.use_tls}
                      onCheckedChange={(checked) => updateNested('email_config', { use_tls: checked })}
                      disabled={disabled}
                    />
                    <Label>Usar TLS</Label>
                  </div>
                </div>
              )}

              {tab === 'whatsapp' && form.whatsapp_config && (
                <div className="grid gap-4 sm:grid-cols-2">
                  <div className="flex items-center gap-2 sm:col-span-2">
                    <Switch
                      checked={form.whatsapp_config.enabled}
                      onCheckedChange={(checked) => updateNested('whatsapp_config', { enabled: checked })}
                      disabled={disabled}
                    />
                    <Label>WhatsApp activo</Label>
                  </div>
                  <FieldRow label="Fornecedor">
                    <Select
                      value={form.whatsapp_config.provider}
                      onValueChange={(v) => updateNested('whatsapp_config', { provider: v })}
                      disabled={disabled}
                    >
                      <SelectTrigger><SelectValue /></SelectTrigger>
                      <SelectContent>
                        <SelectItem value="meta">Meta</SelectItem>
                        <SelectItem value="twilio">Twilio</SelectItem>
                        <SelectItem value="other">Outro</SelectItem>
                      </SelectContent>
                    </Select>
                  </FieldRow>
                  <FieldRow label="URL da API">
                    <Input
                      value={form.whatsapp_config.api_url}
                      onChange={(e) => updateNested('whatsapp_config', { api_url: e.target.value })}
                      disabled={disabled}
                    />
                  </FieldRow>
                  <FieldRow label="Token da API">
                    <Input
                      type="password"
                      value={form.whatsapp_config.api_token}
                      onChange={(e) => updateNested('whatsapp_config', { api_token: e.target.value })}
                      disabled={disabled}
                      placeholder={form.whatsapp_config.api_token_configured ? '********' : 'Não configurado'}
                    />
                  </FieldRow>
                  <FieldRow label="ID do número">
                    <Input
                      value={form.whatsapp_config.phone_number_id}
                      onChange={(e) => updateNested('whatsapp_config', { phone_number_id: e.target.value })}
                      disabled={disabled}
                    />
                  </FieldRow>
                  <FieldRow label="Remetente padrão">
                    <Input
                      value={form.whatsapp_config.default_from}
                      onChange={(e) => updateNested('whatsapp_config', { default_from: e.target.value })}
                      disabled={disabled}
                    />
                  </FieldRow>
                </div>
              )}

              {tab === 'maps' && form.google_maps_config && (
                <div className="grid gap-4 sm:grid-cols-2">
                  <FieldRow label="Chave API" className="sm:col-span-2">
                    <Input
                      type="password"
                      value={form.google_maps_config.api_key}
                      onChange={(e) => updateNested('google_maps_config', { api_key: e.target.value })}
                      disabled={disabled}
                      placeholder={form.google_maps_config.api_key_configured ? '********' : 'Não configurada'}
                    />
                  </FieldRow>
                  <FieldRow label="Map ID">
                    <Input
                      value={form.google_maps_config.map_id}
                      onChange={(e) => updateNested('google_maps_config', { map_id: e.target.value })}
                      disabled={disabled}
                    />
                  </FieldRow>
                  <FieldRow label="Zoom padrão">
                    <Input
                      type="number"
                      value={form.google_maps_config.default_zoom}
                      onChange={(e) =>
                        updateNested('google_maps_config', { default_zoom: Number(e.target.value) })
                      }
                      disabled={disabled}
                    />
                  </FieldRow>
                  <FieldRow label="Latitude central">
                    <Input
                      type="number"
                      step="0.0001"
                      value={form.google_maps_config.default_center_lat}
                      onChange={(e) =>
                        updateNested('google_maps_config', { default_center_lat: Number(e.target.value) })
                      }
                      disabled={disabled}
                    />
                  </FieldRow>
                  <FieldRow label="Longitude central">
                    <Input
                      type="number"
                      step="0.0001"
                      value={form.google_maps_config.default_center_lng}
                      onChange={(e) =>
                        updateNested('google_maps_config', { default_center_lng: Number(e.target.value) })
                      }
                      disabled={disabled}
                    />
                  </FieldRow>
                </div>
              )}

              {tab === 'aprovacoes' && form.approval_defaults && (
                <div className="grid gap-4 sm:grid-cols-2">
                  <FieldRow label="SLA padrão (minutos)">
                    <Input
                      type="number"
                      value={form.approval_defaults.default_sla_minutes}
                      onChange={(e) =>
                        updateNested('approval_defaults', { default_sla_minutes: Number(e.target.value) })
                      }
                      disabled={disabled}
                    />
                  </FieldRow>
                  <FieldRow label="Modo padrão">
                    <Select
                      value={form.approval_defaults.default_mode}
                      onValueChange={(v) => updateNested('approval_defaults', { default_mode: v })}
                      disabled={disabled}
                    >
                      <SelectTrigger><SelectValue /></SelectTrigger>
                      <SelectContent>
                        <SelectItem value="sequential">Sequencial</SelectItem>
                        <SelectItem value="parallel">Paralelo</SelectItem>
                      </SelectContent>
                    </Select>
                  </FieldRow>
                  <FieldRow label="Desconto que exige aprovação (%)">
                    <Input
                      type="number"
                      value={form.approval_defaults.require_discount_approval_pct}
                      onChange={(e) =>
                        updateNested('approval_defaults', {
                          require_discount_approval_pct: Number(e.target.value),
                        })
                      }
                      disabled={disabled}
                    />
                  </FieldRow>
                  <FieldRow label="Cron SLA (hint)">
                    <Input
                      value={form.approval_defaults.process_sla_cron_hint}
                      onChange={(e) =>
                        updateNested('approval_defaults', { process_sla_cron_hint: e.target.value })
                      }
                      disabled={disabled}
                    />
                  </FieldRow>
                  <div className="flex items-center gap-2 sm:col-span-2">
                    <Switch
                      checked={form.approval_defaults.auto_execute}
                      onCheckedChange={(checked) => updateNested('approval_defaults', { auto_execute: checked })}
                      disabled={disabled}
                    />
                    <Label>Execução automática após aprovação</Label>
                  </div>
                </div>
              )}

              {tab === 'backup' && form.backup_settings && (
                <div className="grid gap-4 sm:grid-cols-2">
                  <div className="flex items-center gap-2 sm:col-span-2">
                    <Switch
                      checked={form.backup_settings.enabled}
                      onCheckedChange={(checked) => updateNested('backup_settings', { enabled: checked })}
                      disabled={disabled}
                    />
                    <Label>Backups activos</Label>
                  </div>
                  <FieldRow label="Frequência">
                    <Select
                      value={form.backup_settings.frequency}
                      onValueChange={(v) => updateNested('backup_settings', { frequency: v })}
                      disabled={disabled}
                    >
                      <SelectTrigger><SelectValue /></SelectTrigger>
                      <SelectContent>
                        <SelectItem value="daily">Diário</SelectItem>
                        <SelectItem value="weekly">Semanal</SelectItem>
                        <SelectItem value="monthly">Mensal</SelectItem>
                      </SelectContent>
                    </Select>
                  </FieldRow>
                  <FieldRow label="Retenção (dias)">
                    <Input
                      type="number"
                      value={form.backup_settings.retention_days}
                      onChange={(e) =>
                        updateNested('backup_settings', { retention_days: Number(e.target.value) })
                      }
                      disabled={disabled}
                    />
                  </FieldRow>
                  <FieldRow label="Caminho de armazenamento">
                    <Input
                      value={form.backup_settings.storage_path}
                      onChange={(e) => updateNested('backup_settings', { storage_path: e.target.value })}
                      disabled={disabled}
                    />
                  </FieldRow>
                  <FieldRow label="E-mail de notificação">
                    <Input
                      value={form.backup_settings.notify_email}
                      onChange={(e) => updateNested('backup_settings', { notify_email: e.target.value })}
                      disabled={disabled}
                    />
                  </FieldRow>
                </div>
              )}

              {tab === 'seguranca' && form.security_settings && (
                <div className="grid gap-4 sm:grid-cols-2">
                  <FieldRow label="Tentativas máx. de login">
                    <Input
                      type="number"
                      value={form.security_settings.max_failed_login_attempts}
                      onChange={(e) =>
                        updateNested('security_settings', {
                          max_failed_login_attempts: Number(e.target.value),
                        })
                      }
                      disabled={disabled}
                    />
                  </FieldRow>
                  <FieldRow label="Bloqueio (minutos)">
                    <Input
                      type="number"
                      value={form.security_settings.lockout_minutes}
                      onChange={(e) =>
                        updateNested('security_settings', { lockout_minutes: Number(e.target.value) })
                      }
                      disabled={disabled}
                    />
                  </FieldRow>
                  <FieldRow label="Timeout de sessão (min)">
                    <Input
                      type="number"
                      value={form.security_settings.session_timeout_minutes}
                      onChange={(e) =>
                        updateNested('security_settings', { session_timeout_minutes: Number(e.target.value) })
                      }
                      disabled={disabled}
                    />
                  </FieldRow>
                  <FieldRow label="Tamanho mín. da palavra-passe">
                    <Input
                      type="number"
                      value={form.security_settings.password_min_length}
                      onChange={(e) =>
                        updateNested('security_settings', { password_min_length: Number(e.target.value) })
                      }
                      disabled={disabled}
                    />
                  </FieldRow>
                  <FieldRow label="Troca obrigatória (dias)">
                    <Input
                      type="number"
                      value={form.security_settings.require_password_change_days}
                      onChange={(e) =>
                        updateNested('security_settings', {
                          require_password_change_days: Number(e.target.value),
                        })
                      }
                      disabled={disabled}
                    />
                  </FieldRow>
                  <FieldRow label="Upload máximo (MB)">
                    <Input
                      type="number"
                      value={form.security_settings.max_upload_size_mb}
                      onChange={(e) =>
                        updateNested('security_settings', { max_upload_size_mb: Number(e.target.value) })
                      }
                      disabled={disabled}
                    />
                  </FieldRow>
                </div>
              )}
            </CardContent>
          </Card>
        )}
      </PageState>
    </div>
  )
}
