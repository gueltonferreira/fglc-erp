import { useState } from 'react'
import { History } from 'lucide-react'
import { Button } from '@/components/ui/button'
import {
  Dialog,
  DialogContent,
  DialogHeader,
  DialogTitle,
} from '@/components/ui/dialog'
import { formatDateTime } from '@/lib/locale'
import { formatMoney } from '@/lib/sale-utils'
import type { DealPriceHistoryEntry } from '@/types/contract'

interface DealPriceAdminBannerProps {
  hasAdministrativeChange?: boolean
  priceVersion?: number
  history?: DealPriceHistoryEntry[]
}

export function DealPriceAdminBanner({
  hasAdministrativeChange,
  priceVersion = 0,
  history = [],
}: DealPriceAdminBannerProps) {
  const [open, setOpen] = useState(false)
  if (!hasAdministrativeChange) return null

  const sorted = [...history].sort((a, b) => b.version - a.version)

  return (
    <>
      <div className="rounded-md border border-amber-300/80 bg-amber-50 px-3 py-2 text-sm text-amber-950 dark:border-amber-700 dark:bg-amber-950/40 dark:text-amber-100">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <p>
            Este contrato sofreu alteração administrativa de preço
            {priceVersion > 0 ? ` (versão ${priceVersion})` : ''}.
          </p>
          <Button type="button" size="sm" variant="outline" onClick={() => setOpen(true)}>
            <History className="mr-1 h-3.5 w-3.5" />
            Ver histórico
          </Button>
        </div>
      </div>

      <Dialog open={open} onOpenChange={setOpen}>
        <DialogContent className="max-w-lg">
          <DialogHeader>
            <DialogTitle>Histórico de alterações de preço</DialogTitle>
          </DialogHeader>
          <div className="max-h-[60vh] space-y-3 overflow-y-auto text-sm">
            {sorted.length === 0 ? (
              <p className="text-muted-foreground">Sem registos de histórico.</p>
            ) : (
              sorted.map((entry) => (
                <div key={entry.version} className="rounded-md border p-3">
                  <div className="mb-1 flex flex-wrap items-center justify-between gap-2 font-medium">
                    <span>Versão {entry.version}</span>
                    <span className="text-xs font-normal text-muted-foreground">
                      {entry.changed_at ? formatDateTime(entry.changed_at) : '—'}
                    </span>
                  </div>
                  <p>
                    {entry.previous_amount != null
                      ? `${formatMoney(entry.previous_amount)} → ${formatMoney(entry.new_amount)}`
                      : formatMoney(entry.new_amount)}
                  </p>
                  <p className="mt-1 text-muted-foreground">{entry.reason}</p>
                  <p className="mt-1 text-xs text-muted-foreground">
                    {[entry.user_email, entry.role, entry.workflow_step]
                      .filter(Boolean)
                      .join(' · ') || '—'}
                  </p>
                </div>
              ))
            )}
          </div>
        </DialogContent>
      </Dialog>
    </>
  )
}
