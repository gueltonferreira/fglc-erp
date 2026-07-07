import { api } from '@/services/api'
import type {
  ColumnMapping,
  ImportField,
  ImportLotsResponse,
  ParseLotsResponse,
  ValidateLotsResponse,
} from '@/types/data-import'

export const dataImportService = {
  getFields: () =>
    api.get<{ fields: ImportField[] }>('/data-import/lots/fields').then((r) => r.data.fields),

  downloadTemplate: async () => {
    const response = await api.get('/data-import/lots/template', { responseType: 'blob' })
    const url = window.URL.createObjectURL(new Blob([response.data]))
    const link = document.createElement('a')
    link.href = url
    link.setAttribute('download', 'modelo-importacao-lotes.xlsx')
    document.body.appendChild(link)
    link.click()
    link.remove()
    window.URL.revokeObjectURL(url)
  },

  exportLots: async (developmentId: string) => {
    const response = await api.get('/data-import/lots/export', {
      params: { development_id: developmentId },
      responseType: 'blob',
    })
    const url = window.URL.createObjectURL(new Blob([response.data]))
    const link = document.createElement('a')
    link.href = url
    link.setAttribute('download', 'lotes-exportados.xlsx')
    document.body.appendChild(link)
    link.click()
    link.remove()
    window.URL.revokeObjectURL(url)
  },

  parseFile: async (file: File): Promise<ParseLotsResponse> => {
    const form = new FormData()
    form.append('file', file)
    const response = await api.post<ParseLotsResponse>('/data-import/lots/parse', form, {
      headers: { 'Content-Type': 'multipart/form-data' },
    })
    return response.data
  },

  validate: (payload: {
    development_id: string
    column_mapping: ColumnMapping
    rows: Record<string, unknown>[]
  }) =>
    api.post<ValidateLotsResponse>('/data-import/lots/validate', payload).then((r) => r.data),

  import: (payload: {
    development_id: string
    column_mapping: ColumnMapping
    rows: Record<string, unknown>[]
  }) => api.post<ImportLotsResponse>('/data-import/lots/import', payload).then((r) => r.data),
}
