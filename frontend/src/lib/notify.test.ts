import { describe, expect, it, vi } from 'vitest'

import { notify } from './notify'

vi.mock('sonner', () => ({
  toast: {
    success: vi.fn(),
    error: vi.fn(),
    info: vi.fn(),
    warning: vi.fn(),
    promise: vi.fn(),
    loading: vi.fn(),
    dismiss: vi.fn(),
  },
}))

describe('notify', () => {
  it('coerces FastAPI validation detail arrays to readable text', async () => {
    const { toast } = await import('sonner')

    notify.error([
      { type: 'missing', loc: ['body', 'file'], msg: 'Field required', input: null },
    ])

    expect(toast.error).toHaveBeenCalledWith('file: Field required', {
      description: undefined,
      duration: 6000,
    })
  })
})
