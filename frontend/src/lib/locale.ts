/** Configuração regional do FGLC ERP (Moçambique). */
export const APP_LOCALE = 'pt-MZ'
export const APP_CURRENCY = 'MZN'
export const CURRENCY_SYMBOL = 'Mt'
export const DEFAULT_COUNTRY = 'Moçambique'

export function formatDate(value: Date | string | number): string {
  return new Date(value).toLocaleDateString(APP_LOCALE)
}

export function formatDateTime(value: Date | string | number): string {
  return new Date(value).toLocaleString(APP_LOCALE)
}

/** Formata valores monetários para apresentação ao utilizador (ex.: `25 000 Mt`). */
export function formatMetical(value: number | string | null | undefined): string {
  if (value === null || value === undefined || value === '') return '—'
  const num = typeof value === 'string' ? Number(value) : value
  if (Number.isNaN(num)) return '—'
  const formatted = new Intl.NumberFormat(APP_LOCALE, {
    maximumFractionDigits: 0,
  }).format(num)
  return `${formatted} ${CURRENCY_SYMBOL}`
}
