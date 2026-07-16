import { toast } from 'sonner'

import { formatFastApiDetail } from '@/lib/api-error'

function asToastText(message: unknown, fallback = ''): string {
  if (typeof message === 'string') return message
  if (message === undefined || message === null) return fallback
  return formatFastApiDetail(message, fallback || 'Ocorreu um erro.')
}

export const notify = {
  success: (message: unknown, description?: unknown) =>
    toast.success(asToastText(message, 'Operação concluída com sucesso'), {
      description: description ? asToastText(description) : undefined,
      duration: 4000,
    }),
  error: (message: unknown, description?: unknown) =>
    toast.error(asToastText(message, 'Não foi possível concluir a operação'), {
      description: description ? asToastText(description) : undefined,
      duration: 6000,
    }),
  info: (message: unknown, description?: unknown) =>
    toast.info(asToastText(message), {
      description: description ? asToastText(description) : undefined,
      duration: 4000,
    }),
  warning: (message: unknown, description?: unknown) =>
    toast.warning(asToastText(message), {
      description: description ? asToastText(description) : undefined,
      duration: 5000,
    }),
  message: (message: unknown, description?: unknown) =>
    toast(asToastText(message), { description: description ? asToastText(description) : undefined }),
  promise: toast.promise,
  loading: (message: string) => toast.loading(message),
  dismiss: (id?: string | number) => toast.dismiss(id),
}
