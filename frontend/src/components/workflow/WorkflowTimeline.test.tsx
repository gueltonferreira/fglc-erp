import { render, screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import { WorkflowTimeline } from '@/components/workflow/WorkflowTimeline'
import type { WorkflowTransition } from '@/types/workflow'

const baseTransition: WorkflowTransition = {
  id: '1',
  from_state: 'lead',
  to_state: 'visit_scheduled',
  user_id: null,
  user_name: 'Admin',
  transitioned_at: '2026-07-09T10:00:00Z',
  observations: null,
  location_label: null,
  latitude: null,
  longitude: null,
  document_ids: [],
  metadata_json: null,
}

describe('WorkflowTimeline', () => {
  it('renders empty state when only bootstrap transition exists', () => {
    render(
      <WorkflowTimeline
        transitions={[
          {
            ...baseTransition,
            from_state: 'lead',
            to_state: 'lead',
            observations: 'Início do processo',
          },
        ]}
      />,
    )
    expect(screen.getByText('Sem transições registadas.')).toBeInTheDocument()
  })

  it('renders history entries for real transitions', () => {
    render(<WorkflowTimeline transitions={[baseTransition]} />)
    expect(screen.getByText('Visita Agendada')).toBeInTheDocument()
    expect(screen.getByText(/Admin/)).toBeInTheDocument()
  })

  it('accepts empty transitions array during intermediate loads', () => {
    render(<WorkflowTimeline transitions={[]} />)
    expect(screen.getByText('Sem transições registadas.')).toBeInTheDocument()
  })
})
