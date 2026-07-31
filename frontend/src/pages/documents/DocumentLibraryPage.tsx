import { useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { FileText, Search } from 'lucide-react'
import { PageHeader } from '@/components/common/PageHeader'
import { EmptyState } from '@/components/common/EmptyState'
import { Input } from '@/components/ui/input'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Skeleton } from '@/components/ui/skeleton'
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from '@/components/ui/table'
import { documentationService } from '@/services/documentation'
import { formatDateTime } from '@/lib/locale'

export function DocumentLibraryPage() {
  const [search, setSearch] = useState('')
  const [query, setQuery] = useState('')

  const { data, isLoading } = useQuery({
    queryKey: ['documentation', 'library', query],
    queryFn: () => documentationService.listLibrary({ search: query || undefined, limit: 100 }),
  })

  const items = data?.items ?? []

  return (
    <div className="space-y-6">
      <PageHeader
        title="Biblioteca Documental"
        description="Consulta centralizada de documentos comerciais registados nos negócios"
      />

      <form
        className="flex max-w-md gap-2"
        onSubmit={(e) => {
          e.preventDefault()
          setQuery(search.trim())
        }}
      >
        <div className="relative flex-1">
          <Search className="absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-muted-foreground" />
          <Input
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Referência ou notas..."
            className="pl-9"
          />
        </div>
        <Button type="submit">Pesquisar</Button>
      </form>

      {isLoading ? (
        <Skeleton className="h-64 w-full" />
      ) : items.length === 0 ? (
        <EmptyState
          icon={FileText}
          title="Sem documentos"
          description="Nenhum documento encontrado na biblioteca"
        />
      ) : (
        <div className="rounded-md border">
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead>Tipo</TableHead>
                <TableHead>Referência</TableHead>
                <TableHead>Estado</TableHead>
                <TableHead>Negócio</TableHead>
                <TableHead>Registado</TableHead>
                <TableHead>Anexos</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {items.map((doc) => (
                <TableRow key={doc.id}>
                  <TableCell>{doc.document_type_label}</TableCell>
                  <TableCell>{doc.reference_number ?? '—'}</TableCell>
                  <TableCell>
                    <Badge variant="secondary">{doc.status_label}</Badge>
                  </TableCell>
                  <TableCell className="font-mono text-xs">{doc.workflow_instance_id.slice(0, 8)}…</TableCell>
                  <TableCell>{formatDateTime(doc.created_at)}</TableCell>
                  <TableCell>{doc.attachments?.length ?? 0}</TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        </div>
      )}
    </div>
  )
}
