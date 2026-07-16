import { useEffect, useId, useRef, useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { AlertCircle, Check, Loader2, MapPin, Search } from 'lucide-react'
import {
  Command,
  CommandEmpty,
  CommandGroup,
  CommandItem,
  CommandList,
} from '@/components/ui/command'
import { Badge } from '@/components/ui/badge'
import { Label } from '@/components/ui/label'
import { cn } from '@/lib/utils'
import { useDebouncedValue } from '@/lib/hooks/useDebouncedValue'
import { LotInfoCard } from '@/components/lots/LotInfoCard'
import {
  formatLotDimensions,
  formatLotPrice,
  formatLotReference,
  formatLotStatus,
} from '@/lib/lot-utils'
import { workflowService } from '@/services/workflow'
import type { WorkflowAvailableLot } from '@/types/workflow'

const MIN_SEARCH_LENGTH = 2
const SEARCH_LIMIT = 20

interface LotAssociationSearchProps {
  workflowId: string
  value?: string
  selectedLot?: WorkflowAvailableLot | null
  disabled?: boolean
  onSelect: (lot: WorkflowAvailableLot) => void
}

export function LotAssociationSearch({
  workflowId,
  value,
  selectedLot,
  disabled,
  onSelect,
}: LotAssociationSearchProps) {
  const listboxId = useId()
  const containerRef = useRef<HTMLDivElement>(null)
  const inputRef = useRef<HTMLInputElement>(null)
  const [open, setOpen] = useState(false)
  const [query, setQuery] = useState('')
  const debouncedQuery = useDebouncedValue(query, 300)

  const shouldSearch = debouncedQuery.trim().length >= MIN_SEARCH_LENGTH

  const { data, isLoading, isFetching, isError, error } = useQuery({
    queryKey: ['workflow', workflowId, 'available-lots', debouncedQuery],
    queryFn: () =>
      workflowService.searchAvailableLots(workflowId, debouncedQuery.trim(), SEARCH_LIMIT),
    enabled: shouldSearch && open,
    staleTime: 30_000,
  })

  const results = data?.items ?? []
  const showLoading = shouldSearch && (isLoading || isFetching)
  const showMinChars = query.trim().length > 0 && query.trim().length < MIN_SEARCH_LENGTH

  useEffect(() => {
    const handlePointerDown = (event: MouseEvent) => {
      if (!containerRef.current?.contains(event.target as Node)) {
        setOpen(false)
      }
    }
    document.addEventListener('mousedown', handlePointerDown)
    return () => document.removeEventListener('mousedown', handlePointerDown)
  }, [])

  const handleSelect = (lot: WorkflowAvailableLot) => {
    onSelect(lot)
    setQuery(formatLotReference(lot))
    setOpen(false)
    inputRef.current?.blur()
  }

  return (
    <div className="space-y-4">
      <div ref={containerRef} className="relative space-y-2">
        <Label htmlFor={`${listboxId}-input`}>Pesquisar lote disponível</Label>
        <div
          className={cn(
            'flex items-center gap-2 rounded-md border bg-background px-3 shadow-sm transition-colors',
            open && 'ring-2 ring-ring ring-offset-2 ring-offset-background',
            disabled && 'opacity-60',
          )}
        >
          <Search className="h-4 w-4 shrink-0 text-muted-foreground" aria-hidden />
          <input
            ref={inputRef}
            id={`${listboxId}-input`}
            type="text"
            role="combobox"
            aria-expanded={open}
            aria-controls={listboxId}
            aria-autocomplete="list"
            autoComplete="off"
            disabled={disabled}
            placeholder="Número, referência, empreendimento, quadra, bloco…"
            className="flex h-11 w-full bg-transparent text-sm outline-none placeholder:text-muted-foreground disabled:cursor-not-allowed"
            value={query}
            onChange={(event) => {
              setQuery(event.target.value)
              setOpen(true)
            }}
            onFocus={() => setOpen(true)}
            onKeyDown={(event) => {
              if (event.key === 'Escape') {
                setOpen(false)
                inputRef.current?.blur()
              }
            }}
          />
          {showLoading && (
            <Loader2 className="h-4 w-4 shrink-0 animate-spin text-muted-foreground" aria-hidden />
          )}
        </div>

        {open && (
          <div
            className="absolute z-50 mt-1 w-full overflow-hidden rounded-md border bg-popover text-popover-foreground shadow-lg"
            role="presentation"
          >
            <Command shouldFilter={false}>
              <CommandList id={listboxId} role="listbox" aria-label="Lotes disponíveis">
                {showMinChars && (
                  <div className="px-3 py-6 text-center text-sm text-muted-foreground">
                    Digite pelo menos {MIN_SEARCH_LENGTH} caracteres para pesquisar.
                  </div>
                )}

                {!showMinChars && !shouldSearch && (
                  <div className="px-3 py-6 text-center text-sm text-muted-foreground">
                    Pesquise por lote, empreendimento ou quadra.
                  </div>
                )}

                {isError && (
                  <div className="flex items-start gap-2 px-3 py-4 text-sm text-destructive">
                    <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
                    <span>
                      {(error as { response?: { data?: { detail?: string } } })?.response?.data
                        ?.detail ?? 'Não foi possível carregar os lotes.'}
                    </span>
                  </div>
                )}

                {shouldSearch && !showLoading && !isError && results.length === 0 && (
                  <CommandEmpty>Nenhum lote disponível encontrado.</CommandEmpty>
                )}

                {shouldSearch && !isError && results.length > 0 && (
                  <CommandGroup heading={`${results.length} resultado(s)`}>
                    {results.map((lot) => (
                      <CommandItem
                        key={lot.id}
                        value={lot.id}
                        onSelect={() => handleSelect(lot)}
                        className="flex flex-col items-start gap-1 py-3"
                      >
                        <div className="flex w-full items-center gap-2">
                          <span className="font-medium">{formatLotReference(lot)}</span>
                          {value === lot.id && (
                            <Check className="ml-auto h-4 w-4 text-primary" aria-hidden />
                          )}
                        </div>
                        <div className="flex w-full flex-wrap items-center gap-x-3 gap-y-1 text-xs text-muted-foreground">
                          <span className="inline-flex items-center gap-1">
                            <MapPin className="h-3 w-3" />
                            {lot.development_name ?? 'Empreendimento'}
                          </span>
                          <span>{formatLotDimensions(lot)}</span>
                          <span className="font-medium text-foreground">
                            {formatLotPrice(lot.price)}
                          </span>
                          <Badge variant="secondary" className="h-5 px-1.5 text-[10px]">
                            {formatLotStatus(lot.status)}
                          </Badge>
                        </div>
                      </CommandItem>
                    ))}
                  </CommandGroup>
                )}
              </CommandList>
            </Command>
          </div>
        )}
      </div>

      {selectedLot && <LotSelectionConfirmCard lot={selectedLot} />}
    </div>
  )
}

export function LotSelectionConfirmCard({ lot }: { lot: WorkflowAvailableLot }) {
  return (
    <LotInfoCard
      lot={lot}
      title="Lote seleccionado"
      className="border-primary/30 bg-primary/5"
      footer={
        <div className="grid gap-2 text-sm sm:grid-cols-2">
          <div>
            <p className="text-muted-foreground">Preço</p>
            <p className="font-medium">{formatLotPrice(lot.price)}</p>
          </div>
          <div>
            <p className="text-muted-foreground">Quadra / Bloco</p>
            <p className="font-medium">{lot.block ?? '—'}</p>
          </div>
        </div>
      }
    />
  )
}
