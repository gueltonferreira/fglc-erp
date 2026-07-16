import { useMemo, useState } from 'react'
import { Link, useNavigate, useSearchParams } from 'react-router-dom'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { ArrowLeft } from 'lucide-react'
import { PageHeader } from '@/components/common/PageHeader'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from '@/components/ui/select'
import { notifyAxiosError } from '@/lib/api-error'
import { formatMoney } from '@/lib/sale-utils'
import { notify } from '@/lib/notify'
import { invalidateGisMapQueries } from '@/modules/gis/hooks/useDevelopmentMap'
import { clientService, lotService } from '@/services/resources'
import { workflowService } from '@/services/workflow'
import { InlineLoader } from '@/components/feedback/LoadingScreen'

export function StartSaleFromLotPage() {
  const [params] = useSearchParams()
  const lotId = params.get('lot') ?? ''
  const navigate = useNavigate()
  const queryClient = useQueryClient()

  const [mode, setMode] = useState<'new' | 'existing'>('new')
  const [clientId, setClientId] = useState<string>()
  const [fullName, setFullName] = useState('')
  const [phone, setPhone] = useState('')
  const [email, setEmail] = useState('')
  const [clientSearch, setClientSearch] = useState('')

  const { data: lot, isLoading, isError } = useQuery({
    queryKey: ['lots', lotId],
    queryFn: () => lotService.get(lotId),
    enabled: !!lotId,
  })

  const { data: clients } = useQuery({
    queryKey: ['clients', 'reserve', clientSearch],
    queryFn: () => clientService.list({ search: clientSearch || undefined, limit: 20 }),
    enabled: mode === 'existing',
  })

  const clientOptions = useMemo(() => clients?.items ?? [], [clients])

  const reserveMutation = useMutation({
    mutationFn: () =>
      workflowService.reserveFromLot(
        mode === 'existing'
          ? { lot_id: lotId, client_id: clientId }
          : { lot_id: lotId, full_name: fullName, phone: phone || undefined, email: email || undefined },
      ),
    onSuccess: (workflow) => {
      void queryClient.invalidateQueries({ queryKey: ['sales'] })
      void queryClient.invalidateQueries({ queryKey: ['lots'] })
      void queryClient.invalidateQueries({ queryKey: ['reservations'] })
      void queryClient.invalidateQueries({ queryKey: ['documentation'] })
      void queryClient.invalidateQueries({ queryKey: ['dashboard'] })
      invalidateGisMapQueries(queryClient)
      notify.success('Lote reservado — continue o negócio')
      navigate(`/sales/${workflow.id}`)
    },
    onError: (err) => notifyAxiosError(notify, err, 'Não foi possível reservar o lote'),
  })

  if (!lotId) {
    return <p className="text-sm text-destructive">Lote não indicado.</p>
  }

  if (isLoading) return <InlineLoader message="A carregar lote…" />
  if (isError || !lot) {
    return <p className="text-sm text-destructive">Lote não encontrado.</p>
  }

  if (lot.status !== 'available') {
    return (
      <div className="space-y-4">
        <Button variant="ghost" asChild>
          <Link to={`/map?development=${lot.development_id}&lot=${lot.id}`}>
            <ArrowLeft className="mr-2 h-4 w-4" />
            Voltar ao mapa
          </Link>
        </Button>
        <p className="text-sm text-amber-700">
          O lote {lot.lot_number} não está disponível (estado: {lot.status}).
        </p>
      </div>
    )
  }

  const canSubmit =
    mode === 'existing' ? Boolean(clientId) : fullName.trim().length >= 2

  return (
    <div className="space-y-6">
      <div className="flex items-center gap-2">
        <Button variant="ghost" size="sm" asChild>
          <Link to={`/map?development=${lot.development_id}&lot=${lot.id}`}>
            <ArrowLeft className="mr-2 h-4 w-4" />
            Mapa
          </Link>
        </Button>
      </div>

      <PageHeader
        title={`Reservar lote ${lot.lot_number}`}
        description={`${lot.development_name ?? 'Empreendimento'} · ${formatMoney(lot.price)}`}
      />

      <Card>
        <CardHeader>
          <CardTitle className="text-base">Cliente</CardTitle>
        </CardHeader>
        <CardContent className="space-y-4">
          <div className="flex gap-2">
            <Button
              type="button"
              variant={mode === 'new' ? 'default' : 'outline'}
              size="sm"
              onClick={() => setMode('new')}
            >
              Novo cliente
            </Button>
            <Button
              type="button"
              variant={mode === 'existing' ? 'default' : 'outline'}
              size="sm"
              onClick={() => setMode('existing')}
            >
              Cliente existente
            </Button>
          </div>

          {mode === 'new' ? (
            <div className="grid gap-3 sm:grid-cols-2">
              <div className="space-y-2 sm:col-span-2">
                <Label htmlFor="full_name">Nome completo</Label>
                <Input
                  id="full_name"
                  value={fullName}
                  onChange={(e) => setFullName(e.target.value)}
                  placeholder="Nome do comprador"
                />
              </div>
              <div className="space-y-2">
                <Label htmlFor="phone">Telefone</Label>
                <Input id="phone" value={phone} onChange={(e) => setPhone(e.target.value)} />
              </div>
              <div className="space-y-2">
                <Label htmlFor="email">E-mail</Label>
                <Input
                  id="email"
                  type="email"
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                />
              </div>
            </div>
          ) : (
            <div className="space-y-3">
              <div className="space-y-2">
                <Label htmlFor="client_search">Pesquisar cliente</Label>
                <Input
                  id="client_search"
                  value={clientSearch}
                  onChange={(e) => setClientSearch(e.target.value)}
                  placeholder="Nome, telefone ou número"
                />
              </div>
              <Select value={clientId} onValueChange={setClientId}>
                <SelectTrigger>
                  <SelectValue placeholder="Seleccionar cliente" />
                </SelectTrigger>
                <SelectContent>
                  {clientOptions.map((client) => (
                    <SelectItem key={client.id} value={client.id}>
                      {client.full_name} · {client.client_number}
                    </SelectItem>
                  ))}
                </SelectContent>
              </Select>
            </div>
          )}

          <Button
            disabled={!canSubmit || reserveMutation.isPending}
            loading={reserveMutation.isPending}
            onClick={() => reserveMutation.mutate()}
          >
            Reservar lote e abrir negócio
          </Button>
        </CardContent>
      </Card>
    </div>
  )
}
