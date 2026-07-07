import { GripVertical, Mail, Phone, User } from 'lucide-react'
import { Badge } from '@/components/ui/badge'
import { Card, CardContent } from '@/components/ui/card'
import { formatNumber } from '@/lib/utils'
import { LEAD_ORIGIN_LABELS, type Lead } from '@/types/crm'

interface LeadCardProps {
  lead: Lead
  onClick?: () => void
  draggable?: boolean
  onDragStart?: (e: React.DragEvent) => void
}

export function LeadCard({ lead, onClick, draggable, onDragStart }: LeadCardProps) {
  return (
    <Card
      className="cursor-pointer transition-shadow hover:shadow-md"
      draggable={draggable}
      onDragStart={onDragStart}
      onClick={onClick}
    >
      <CardContent className="space-y-2 p-3">
        <div className="flex items-start justify-between gap-2">
          <div className="min-w-0 flex-1">
            <p className="truncate text-sm font-semibold">{lead.full_name}</p>
            <p className="text-[11px] text-muted-foreground">{lead.lead_number}</p>
          </div>
          {draggable && <GripVertical className="h-4 w-4 shrink-0 text-muted-foreground/50" />}
        </div>

        {lead.interest && (
          <p className="line-clamp-2 text-xs text-muted-foreground">{lead.interest}</p>
        )}

        <div className="flex flex-wrap gap-1.5">
          <Badge variant="secondary" className="text-[10px]">
            {LEAD_ORIGIN_LABELS[lead.origin] ?? lead.origin}
          </Badge>
          {lead.budget && (
            <Badge variant="outline" className="text-[10px]">
              {formatNumber(Number(lead.budget))} MT
            </Badge>
          )}
        </div>

        <div className="flex flex-col gap-0.5 text-[11px] text-muted-foreground">
          {lead.phone && (
            <span className="flex items-center gap-1">
              <Phone className="h-3 w-3" />
              {lead.phone}
            </span>
          )}
          {lead.email && (
            <span className="flex items-center gap-1 truncate">
              <Mail className="h-3 w-3 shrink-0" />
              {lead.email}
            </span>
          )}
          {lead.owner_name && (
            <span className="flex items-center gap-1">
              <User className="h-3 w-3" />
              {lead.owner_name}
            </span>
          )}
        </div>
      </CardContent>
    </Card>
  )
}
