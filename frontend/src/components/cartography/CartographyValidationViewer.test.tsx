import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it, vi, beforeEach } from 'vitest'
import { CartographyValidationViewer } from '@/components/cartography/CartographyValidationViewer'

vi.mock('@/contexts/AuthContext', () => ({
  useAuth: () => ({ user: { email: 'admin@fglc.com', full_name: 'Admin' } }),
}))

const sampleLot = {
  lot: 235,
  cell_id: 'cell-0235',
  bbox_px: [100, 100, 140, 130] as [number, number, number, number],
  centroid_px: [120, 115] as [number, number],
  centroid_utm: [456000, 7115500] as [number, number],
  block: 'Q08',
  width_m: 30,
  length_m: 40,
  area_m2: 1200,
  dimension_label: '30 × 40 m',
  temp_status: 'pendente_auditoria',
  layer: 'lotes',
}

describe('CartographyValidationViewer audit', () => {
  beforeEach(() => {
    vi.stubGlobal(
      'fetch',
      vi.fn(async (url: string) => {
        if (url.endsWith('/manifest.json')) {
          return new Response(
            JSON.stringify({
              development: 'Vila Cumbula',
              phase: '1.5',
              crs_display: 'pixel',
              crs_source: 'EPSG:32737',
              image_size: [200, 150],
              layers: { lotes: 1 },
              lot_cells: 759,
              assets: [],
            })
          )
        }
        if (url.endsWith('/lots-catalog.json')) {
          return new Response(
            JSON.stringify({
              development: 'Vila Cumbula',
              total: 759,
              source: 'pdf',
              ordering: 'spatial',
              lots: [sampleLot],
            })
          )
        }
        if (url.endsWith('/georef.json')) {
          return new Response(
            JSON.stringify({
              crs: 'EPSG:32737',
              affine_pixel_to_utm: {
                easting: { a: 1, b: 0, tx: 0 },
                northing: { c: 0, d: 1, ty: 0 },
              },
            })
          )
        }
        if (url.endsWith('/planta.svg')) {
          return new Response('<svg viewBox="0 0 1 1"><g id="lotes"></g></svg>')
        }
        return new Response('', { status: 404 })
      })
    )
    vi.stubGlobal('localStorage', {
      store: {} as Record<string, string>,
      getItem(key: string) {
        return this.store[key] ?? null
      },
      setItem(key: string, value: string) {
        this.store[key] = value
      },
    })
  })

  it('mostra contador e pesquisa de lote', async () => {
    render(<CartographyValidationViewer />)
    expect(await screen.findByText('759 lotes')).toBeInTheDocument()
    expect(screen.getByLabelText(/Pesquisar lote/i)).toBeInTheDocument()
    const user = userEvent.setup()
    await user.type(screen.getByLabelText(/Pesquisar lote/i), '235')
    await user.click(screen.getByRole('button', { name: /Pesquisar/i }))
    await waitFor(() => {
      expect(screen.getByText('Lote 235')).toBeInTheDocument()
    })
    expect(screen.getByText('30 × 40 m')).toBeInTheDocument()
    expect(screen.getByText('Q08')).toBeInTheDocument()
  })
})
