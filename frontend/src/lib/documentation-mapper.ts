import type { SaleDocumentationItem } from '@/services/documentation'

export interface DocumentationAttachment {
  id: string
  file_name: string
}

/** Campos primitivos usados na lista de documentação — evita renderizar objetos aninhados da API. */
export interface DocumentationListItem {
  id: string
  workflow_instance_id: string
  document_type_label: string
  status_label: string
  reference_number: string | null
  issued_at: string | null
  created_at: string
  notes: string | null
  attachments: DocumentationAttachment[]
}

function asText(value: unknown, fallback = ''): string {
  if (typeof value === 'string') return value
  if (typeof value === 'number' || typeof value === 'boolean') return String(value)
  return fallback
}

export function toDocumentationListItem(raw: SaleDocumentationItem): DocumentationListItem {
  const attachments = Array.isArray(raw.attachments) ? raw.attachments : []

  return {
    id: asText(raw.id),
    workflow_instance_id: asText(raw.workflow_instance_id),
    document_type_label: asText(raw.document_type_label, asText(raw.document_type, 'Documento')),
    status_label: asText(raw.status_label, asText(raw.status)),
    reference_number: raw.reference_number ?? null,
    issued_at: raw.issued_at ?? null,
    created_at: asText(raw.created_at),
    notes: raw.notes ?? null,
    attachments: attachments
      .map((attachment) => ({
        id: asText(attachment?.id),
        file_name: asText(attachment?.file_name),
      }))
      .filter((attachment) => attachment.id && attachment.file_name),
  }
}

export function toDocumentationListItems(data: unknown): DocumentationListItem[] {
  if (!Array.isArray(data)) return []
  return data
    .filter((item): item is SaleDocumentationItem => Boolean(item) && typeof item === 'object' && 'id' in item)
    .map(toDocumentationListItem)
}
