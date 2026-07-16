import { render, screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import { MemoryRouter } from 'react-router-dom'
import { MapDevelopmentStats } from '@/modules/gis/components/MapDevelopmentStats'
import type { GisLotObject } from '@/modules/gis/types/gis'

const sampleLots: GisLotObject[] = [
  {
    id: 'a',
    code: 'VC-Q01-001',
    lot_number: '001',
    block: 'Q01',
    polygon: null,
    centroid: null,
    width: '30',
    length: '40',
    area: '1200',
    status: 'available',
    deal_id: null,
    client_id: null,
    workflow_id: null,
    client_name: null,
    price: '1000000',
    has_geometry: true,
  },
  {
    id: 'b',
    code: 'VC-Q01-002',
    lot_number: '002',
    block: 'Q01',
    polygon: null,
    centroid: null,
    width: '30',
    length: '40',
    area: '1200',
    status: 'sold',
    deal_id: null,
    client_id: null,
    workflow_id: null,
    client_name: null,
    price: '2000000',
    has_geometry: true,
  },
]

describe('MapDevelopmentStats', () => {
  it('mostra estatísticas operacionais do empreendimento', () => {
    render(
      <MemoryRouter>
        <MapDevelopmentStats
          developmentId="dev-1"
          developmentName="Vila Cumbula"
          lots={sampleLots}
          lotsWithGeometry={2}
          lotsTotal={759}
        />
      </MemoryRouter>,
    )
    expect(screen.getByText(/Vila Cumbula — estatísticas operacionais/)).toBeInTheDocument()
    expect(screen.getByText('Disponíveis')).toBeInTheDocument()
    expect(screen.getByText('Quitados')).toBeInTheDocument()
    expect(screen.getByText(/Abrir mapa operacional/)).toBeInTheDocument()
  })
})
