export type FastApiValidationError = {
  type: string
  loc: (string | number)[]
  msg: string
  input?: unknown
  ctx?: Record<string, unknown>
}

function fieldLabel(loc: (string | number)[] | undefined): string | undefined {
  if (!loc?.length) return undefined
  const parts = loc.filter((part) => part !== 'body')
  if (!parts.length) return undefined
  return parts.map(String).join('.')
}

function formatValidationItem(item: unknown): string | null {
  if (typeof item === 'string') return item
  if (!item || typeof item !== 'object' || !('msg' in item)) return null

  const error = item as FastApiValidationError
  const field = fieldLabel(error.loc)
  return field ? `${field}: ${error.msg}` : error.msg
}

/** Converte `detail` do FastAPI (string ou array de erros 422) em texto legível. */
export function formatFastApiDetail(detail: unknown, fallback = 'Ocorreu um erro.'): string {
  if (typeof detail === 'string') return detail

  if (Array.isArray(detail)) {
    const messages = detail.map(formatValidationItem).filter((message): message is string => Boolean(message))
    if (messages.length > 0) return messages.join('\n')
  }

  return fallback
}

export function formatFastApiDetailForToast(
  detail: unknown,
  fallback = 'Ocorreu um erro.',
): { title: string; description?: string } {
  if (typeof detail === 'string') return { title: detail }

  if (Array.isArray(detail)) {
    const messages = detail.map(formatValidationItem).filter((message): message is string => Boolean(message))
    if (messages.length === 1) return { title: messages[0] }
    if (messages.length > 1) {
      return { title: 'Erro de validação', description: messages.join('\n') }
    }
  }

  return { title: fallback }
}

export function getAxiosErrorDetail(error: unknown): unknown {
  if (!error || typeof error !== 'object' || !('response' in error)) return undefined
  const response = (error as { response?: { data?: { detail?: unknown } } }).response
  return response?.data?.detail
}

export function getAxiosErrorMessage(error: unknown, fallback = 'Ocorreu um erro.'): string {
  const detail = getAxiosErrorDetail(error)
  if (detail !== undefined) return formatFastApiDetail(detail, fallback)
  return fallback
}

export function notifyAxiosError(
  notify: { error: (message: string, description?: string) => void },
  error: unknown,
  fallback: string,
): void {
  const detail = getAxiosErrorDetail(error)
  const { title, description } = formatFastApiDetailForToast(detail, fallback)
  notify.error(title, description)
}
