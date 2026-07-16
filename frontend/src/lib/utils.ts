import { clsx, type ClassValue } from 'clsx'
import { twMerge } from 'tailwind-merge'

import { APP_CURRENCY, APP_LOCALE, formatMetical } from '@/lib/locale'

export function cn(...inputs: ClassValue[]) {
  return twMerge(clsx(inputs))
}

export function formatCurrency(value: number, _currency = APP_CURRENCY) {
  return formatMetical(value)
}

export function formatNumber(value: number) {
  return new Intl.NumberFormat(APP_LOCALE).format(value)
}

export function getInitials(name?: string) {
  if (!name) return '?'
  return name
    .split(' ')
    .filter(Boolean)
    .slice(0, 2)
    .map((part) => part.charAt(0).toUpperCase())
    .join('')
}
