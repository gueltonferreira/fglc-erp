import { Pencil, Trash2 } from 'lucide-react'
import { Button } from '@/components/ui/button'

interface RowActionsProps {
  onEdit?: () => void
  onDelete?: () => void
  canEdit?: boolean
  canDelete?: boolean
}

export function RowActions({ onEdit, onDelete, canEdit = true, canDelete = true }: RowActionsProps) {
  return (
    <div className="flex justify-end gap-1">
      {canEdit && onEdit && (
        <Button
          variant="ghost"
          size="icon"
          onClick={(event) => {
            event.stopPropagation()
            onEdit()
          }}
          aria-label="Editar"
        >
          <Pencil className="h-4 w-4" />
        </Button>
      )}
      {canDelete && onDelete && (
        <Button
          variant="ghost"
          size="icon"
          onClick={(event) => {
            event.stopPropagation()
            onDelete()
          }}
          aria-label="Eliminar"
        >
          <Trash2 className="h-4 w-4 text-destructive" />
        </Button>
      )}
    </div>
  )
}
