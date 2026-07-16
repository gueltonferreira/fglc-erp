import { Search } from 'lucide-react'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from '@/components/ui/select'
import type { GisSearchFilters } from '@/modules/gis/types/gis'
import { GIS_FILTER_STATUSES, GIS_STATUS_LABELS } from '@/modules/gis/theme/status-theme'

interface SearchPanelProps {
  filters: GisSearchFilters
  onChange: (filters: GisSearchFilters) => void
  onSearch: () => void
  loading?: boolean
  developmentName?: string
}

export function SearchPanel({
  filters,
  onChange,
  onSearch,
  loading,
  developmentName,
}: SearchPanelProps) {
  return (
    <div className="space-y-3 rounded-lg border bg-background/95 p-3 shadow-sm backdrop-blur">
      <p className="text-xs font-semibold uppercase tracking-wide text-muted-foreground">
        Pesquisa operacional
      </p>
      {developmentName && (
        <p className="text-xs text-muted-foreground">Empreendimento: {developmentName}</p>
      )}
      <div className="grid gap-2">
        <div>
          <Label className="text-xs">Número do lote / código</Label>
          <Input
            placeholder="ex: 001 ou VC-Q08-025"
            value={filters.code ?? ''}
            onChange={(e) => onChange({ ...filters, code: e.target.value || undefined })}
            onKeyDown={(e) => e.key === 'Enter' && onSearch()}
          />
        </div>
        <div>
          <Label className="text-xs">Cliente / proprietário</Label>
          <Input
            placeholder="Nome do cliente…"
            value={filters.client ?? ''}
            onChange={(e) => onChange({ ...filters, client: e.target.value || undefined })}
            onKeyDown={(e) => e.key === 'Enter' && onSearch()}
          />
        </div>
        <div>
          <Label className="text-xs">Responsável comercial</Label>
          <Input
            placeholder="Nome do vendedor…"
            value={filters.owner ?? ''}
            onChange={(e) => onChange({ ...filters, owner: e.target.value || undefined })}
            onKeyDown={(e) => e.key === 'Enter' && onSearch()}
          />
        </div>
        <div>
          <Label className="text-xs">Telefone</Label>
          <Input
            placeholder="ex: +258 84…"
            value={filters.phone ?? ''}
            onChange={(e) => onChange({ ...filters, phone: e.target.value || undefined })}
            onKeyDown={(e) => e.key === 'Enter' && onSearch()}
          />
        </div>
        <div>
          <Label className="text-xs">Contrato</Label>
          <Input
            placeholder="Nº contrato…"
            value={filters.contract ?? ''}
            onChange={(e) => onChange({ ...filters, contract: e.target.value || undefined })}
            onKeyDown={(e) => e.key === 'Enter' && onSearch()}
          />
        </div>
        <div>
          <Label className="text-xs">Quadra</Label>
          <Input
            placeholder="ex: Q08"
            value={filters.block ?? ''}
            onChange={(e) => onChange({ ...filters, block: e.target.value || undefined })}
            onKeyDown={(e) => e.key === 'Enter' && onSearch()}
          />
        </div>
        <div>
          <Label className="text-xs">Dimensão</Label>
          <Input
            placeholder="ex: 30x40"
            value={filters.dimension ?? ''}
            onChange={(e) => onChange({ ...filters, dimension: e.target.value || undefined })}
            onKeyDown={(e) => e.key === 'Enter' && onSearch()}
          />
        </div>
        <div>
          <Label className="text-xs">Estado</Label>
          <Select
            value={filters.status ?? '__all__'}
            onValueChange={(v) =>
              onChange({ ...filters, status: v === '__all__' ? undefined : v })
            }
          >
            <SelectTrigger>
              <SelectValue placeholder="Todos" />
            </SelectTrigger>
            <SelectContent>
              <SelectItem value="__all__">Todos</SelectItem>
              {GIS_FILTER_STATUSES.map((s) => (
                <SelectItem key={s} value={s}>
                  {GIS_STATUS_LABELS[s]}
                </SelectItem>
              ))}
            </SelectContent>
          </Select>
        </div>
      </div>
      <div className="flex gap-2">
        <Button className="flex-1" size="sm" onClick={onSearch} disabled={loading}>
          <Search className="mr-2 h-4 w-4" />
          Pesquisar e focar
        </Button>
        <Button
          className="shrink-0"
          size="sm"
          variant="outline"
          onClick={() => onChange({})}
          type="button"
        >
          Limpar
        </Button>
      </div>
    </div>
  )
}
