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
}

export function SearchPanel({ filters, onChange, onSearch, loading }: SearchPanelProps) {
  return (
    <div className="space-y-3 rounded-lg border bg-background/95 p-3 shadow-sm backdrop-blur">
      <p className="text-xs font-semibold uppercase tracking-wide text-muted-foreground">
        Pesquisa e filtros
      </p>
      <div className="grid gap-2">
        <div>
          <Label className="text-xs">Código</Label>
          <Input
            placeholder="Código ou número…"
            value={filters.code ?? ''}
            onChange={(e) => onChange({ ...filters, code: e.target.value || undefined })}
          />
        </div>
        <div>
          <Label className="text-xs">Cliente</Label>
          <Input
            placeholder="Nome ou nº cliente…"
            value={filters.client ?? ''}
            onChange={(e) => onChange({ ...filters, client: e.target.value || undefined })}
          />
        </div>
        <div>
          <Label className="text-xs">Quadra</Label>
          <Input
            placeholder="Quadra…"
            value={filters.block ?? ''}
            onChange={(e) => onChange({ ...filters, block: e.target.value || undefined })}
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
      <Button className="w-full" size="sm" onClick={onSearch} disabled={loading}>
        <Search className="mr-2 h-4 w-4" />
        Pesquisar
      </Button>
    </div>
  )
}
