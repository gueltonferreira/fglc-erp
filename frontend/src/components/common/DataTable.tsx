import type { ReactNode } from 'react'
import { Inbox } from 'lucide-react'
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from '@/components/ui/table'
import { Skeleton } from '@/components/ui/skeleton'
import { cn } from '@/lib/utils'

export interface DataTableColumn<T> {
  key: string
  header: ReactNode
  cell?: (row: T) => ReactNode
  className?: string
  align?: 'left' | 'center' | 'right'
}

interface DataTableProps<T> {
  columns: DataTableColumn<T>[]
  data: T[]
  getRowId?: (row: T) => string
  loading?: boolean
  skeletonRows?: number
  emptyTitle?: string
  emptyDescription?: string
  onRowClick?: (row: T) => void
  className?: string
}

const alignClass = {
  left: 'text-left',
  center: 'text-center',
  right: 'text-right',
} as const

function resolveRowId<T>(row: T, index: number, getRowId?: (row: T) => string): string {
  if (getRowId) {
    return getRowId(row)
  }

  const record = row as Record<string, unknown>
  const fallback =
    record.id ??
    record.uuid ??
    record.code

  if (fallback != null && fallback !== '') {
    return String(fallback)
  }

  return `row-${index}`
}

export function DataTable<T>({
  columns,
  data,
  getRowId,
  loading = false,
  skeletonRows = 5,
  emptyTitle = 'Sem registos',
  emptyDescription = 'Ainda não existem dados para apresentar.',
  onRowClick,
  className,
}: DataTableProps<T>) {
  return (
    <div className={cn('rounded-xl border bg-card', className)}>
      <Table>
        <TableHeader>
          <TableRow className="hover:bg-transparent">
            {columns.map((column) => (
              <TableHead key={column.key} className={cn(alignClass[column.align ?? 'left'], column.className)}>
                {column.header}
              </TableHead>
            ))}
          </TableRow>
        </TableHeader>
        <TableBody>
          {loading ? (
            Array.from({ length: skeletonRows }).map((_, rowIndex) => (
              <TableRow key={`skeleton-${rowIndex}`} className="hover:bg-transparent">
                {columns.map((column) => (
                  <TableCell key={column.key} className={column.className}>
                    <Skeleton className="h-4 w-full max-w-[160px]" />
                  </TableCell>
                ))}
              </TableRow>
            ))
          ) : data.length === 0 ? (
            <TableRow className="hover:bg-transparent">
              <TableCell colSpan={columns.length} className="py-16">
                <div className="flex flex-col items-center justify-center gap-2 text-center">
                  <span className="flex h-12 w-12 items-center justify-center rounded-full bg-muted text-muted-foreground">
                    <Inbox className="h-6 w-6" />
                  </span>
                  <p className="text-sm font-medium text-foreground">{emptyTitle}</p>
                  <p className="max-w-xs text-xs text-muted-foreground">{emptyDescription}</p>
                </div>
              </TableCell>
            </TableRow>
          ) : (
            data.map((row, index) => (
              <TableRow
                key={resolveRowId(row, index, getRowId)}
                onClick={onRowClick ? () => onRowClick(row) : undefined}
                className={onRowClick ? 'cursor-pointer' : undefined}
              >
                {columns.map((column) => (
                  <TableCell key={column.key} className={cn(alignClass[column.align ?? 'left'], column.className)}>
                    {column.cell ? column.cell(row) : String((row as Record<string, unknown>)[column.key] ?? '')}
                  </TableCell>
                ))}
              </TableRow>
            ))
          )}
        </TableBody>
      </Table>
    </div>
  )
}
