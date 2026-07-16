import { describe, expect, it } from 'vitest'

import { formatFastApiDetail, formatFastApiDetailForToast } from './api-error'

describe('formatFastApiDetail', () => {
  it('returns string detail unchanged', () => {
    expect(formatFastApiDetail('Workflow inválido')).toBe('Workflow inválido')
  })

  it('extracts msg from FastAPI validation array', () => {
    const detail = [
      { type: 'missing', loc: ['body', 'document_type'], msg: 'Field required', input: null },
      { type: 'missing', loc: ['body', 'file'], msg: 'Field required', input: null },
    ]

    expect(formatFastApiDetail(detail)).toBe(
      'document_type: Field required\nfile: Field required',
    )
  })

  it('falls back when detail is unknown', () => {
    expect(formatFastApiDetail(undefined, 'Falha')).toBe('Falha')
  })
})

describe('formatFastApiDetailForToast', () => {
  it('uses a single validation message as title', () => {
    expect(
      formatFastApiDetailForToast([
        { type: 'missing', loc: ['body', 'file'], msg: 'Field required', input: null },
      ]),
    ).toEqual({ title: 'file: Field required' })
  })

  it('groups multiple validation messages', () => {
    expect(
      formatFastApiDetailForToast([
        { type: 'missing', loc: ['body', 'document_type'], msg: 'Field required', input: null },
        { type: 'missing', loc: ['body', 'issued_at'], msg: 'Field required', input: null },
      ]),
    ).toEqual({
      title: 'Erro de validação',
      description: 'document_type: Field required\nissued_at: Field required',
    })
  })
})
