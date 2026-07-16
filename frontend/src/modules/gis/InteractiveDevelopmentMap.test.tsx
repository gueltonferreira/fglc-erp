import { describe, expect, it, vi } from 'vitest'
import type { ReactNode } from 'react'
import { render, screen } from '@testing-library/react'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { MemoryRouter } from 'react-router-dom'
import { InteractiveDevelopmentMap } from '@/modules/gis/components/InteractiveDevelopmentMap'

vi.mock('@/contexts/AuthContext', () => ({
  useAuth: () => ({
    hasPermission: () => true,
    hasAnyPermission: () => true,
  }),
}))

vi.mock('@/modules/gis/components/GoogleMapCanvas', () => ({
  GoogleMapCanvas: () => <div data-testid="google-map-canvas">Mapa</div>,
}))

vi.mock('@/modules/gis/hooks/useDevelopmentMap', () => ({
  useDevelopmentMapData: () => ({
    data: {
      development_id: 'dev-1',
      development_name: 'Vila Cumbula',
      development_code: 'VC',
      development_map: { id: 'map-1', name: 'Mapa Oficial', source_type: 'geojson' },
      lots: [
        {
          id: 'lot-1',
          code: 'VC-Q1-001',
          lot_number: '001',
          block: 'Q1',
          polygon: {
            type: 'Polygon',
            coordinates: [[[0, 0], [30, 0], [30, 40], [0, 40], [0, 0]]],
          },
          centroid: [15, 20],
          width: '30',
          length: '40',
          area: '1200',
          status: 'available',
          has_geometry: true,
        },
      ],
      bounds: { min_x: 0, min_y: 0, max_x: 100, max_y: 100 },
      theme: [],
      layers: [{ id: 'lots', label: 'Lotes', visible: true }],
      lots_with_geometry: 1,
      lots_total: 1,
    },
    isLoading: false,
  }),
  useLotDossier: () => ({ data: null, isLoading: false }),
  useGeoJsonImport: () => ({ mutateAsync: vi.fn() }),
}))

vi.mock('@/components/auth/Can', () => ({
  Can: ({ children }: { children: ReactNode }) => children,
}))

vi.mock('@/services/resources', () => ({
  developmentService: {
    list: vi.fn().mockResolvedValue({ items: [{ id: 'dev-1', name: 'Vila Cumbula' }] }),
  },
}))

describe('InteractiveDevelopmentMap', () => {
  it('renders development map with ERP side panel', () => {
    const client = new QueryClient()
    render(
      <QueryClientProvider client={client}>
        <MemoryRouter initialEntries={['/map?development=dev-1']}>
          <InteractiveDevelopmentMap developmentId="dev-1" showDevelopmentSelector={false} />
        </MemoryRouter>
      </QueryClientProvider>,
    )
    expect(screen.getByTestId('google-map-canvas')).toBeInTheDocument()
    expect(
      screen.getByText(/Clique num polígono do mapa para abrir a ficha operacional/),
    ).toBeInTheDocument()
  })

  it('prompts development selection for multi-project support', () => {
    const client = new QueryClient()
    render(
      <QueryClientProvider client={client}>
        <MemoryRouter>
          <InteractiveDevelopmentMap showDevelopmentSelector />
        </MemoryRouter>
      </QueryClientProvider>,
    )
    expect(screen.getByText(/mapa operacional integrado ao módulo Lotes/i)).toBeInTheDocument()
  })
})
