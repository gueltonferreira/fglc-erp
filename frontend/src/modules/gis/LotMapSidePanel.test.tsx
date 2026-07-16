import type { ReactNode } from 'react'
import { render, screen } from '@testing-library/react'
import { describe, expect, it, vi } from 'vitest'
import { MemoryRouter } from 'react-router-dom'

vi.mock('@/components/auth/Can', () => ({
  Can: ({ children }: { children: ReactNode }) => children,
}))
import { LotMapSidePanel } from '@/modules/gis/components/LotMapSidePanel'
import type { GisLotDossier, GisLotObject } from '@/modules/gis/types/gis'

const lot: GisLotObject = {
  id: 'lot-uuid-1',
  code: 'VC-Q08-025',
  lot_number: '025',
  block: 'Q08',
  polygon: null,
  centroid: [100, 200],
  width: '30',
  length: '40',
  area: '1200',
  status: 'available',
  deal_id: null,
  client_id: null,
  workflow_id: null,
  client_name: null,
  price: '2500000',
  has_geometry: true,
}

const dossier: GisLotDossier = {
  lot_id: 'lot-uuid-1',
  code: 'VC-Q08-025',
  lot_number: '025',
  block: 'Q08',
  width: '30',
  length: '40',
  area: '1200',
  price: '2500000',
  status: 'available',
  notes: null,
  development_id: 'dev-1',
  development_name: 'Vila Cumbula',
  client: null,
  lead: null,
  reservation: null,
  balance: null,
  location: {
    utm_easting: 455515,
    utm_northing: 7116520,
    crs: 'EPSG:32737',
    latitude: -26.05,
    longitude: 32.45,
    label: 'Maputo, Quadra Q08, Lote 025',
  },
  deal: null,
  workflow_state: null,
  payments: [],
  contracts: [],
  documents: [],
  timeline: [],
}

describe('LotMapSidePanel', () => {
  it('mostra ficha ERP com lot_id e acções rápidas', () => {
    render(
      <MemoryRouter>
        <LotMapSidePanel lot={lot} dossier={dossier} onClose={() => {}} />
      </MemoryRouter>
    )
    expect(screen.getByText('Interface operacional')).toBeInTheDocument()
    expect(screen.getByText('lot-uuid-1')).toBeInTheDocument()
    expect(screen.getAllByText('Vila Cumbula').length).toBeGreaterThan(0)
    expect(screen.getByRole('link', { name: 'Ficha do lote' })).toBeInTheDocument()
    expect(screen.getByText(/GPS:/)).toBeInTheDocument()
  })
})
