import { describe, it, expect } from 'vitest'
import { render, screen } from '@testing-library/react'
import { WorldProvider } from '../stores/WorldStore'
import AgentStatusMatrix from '../features/world-command/AgentStatusMatrix'

describe('AgentStatusMatrix', () => {
  it('renders the scenario agent header with consensus', () => {
    render(
      <WorldProvider>
        <AgentStatusMatrix />
      </WorldProvider>,
    )
    expect(screen.getByText('Scenario agents')).toBeInTheDocument()
    expect(screen.getByText(/Consensus/)).toBeInTheDocument()
  })

  it('renders agent rows', () => {
    render(
      <WorldProvider>
        <AgentStatusMatrix />
      </WorldProvider>,
    )
    expect(screen.getAllByText(/READY|ANALYZING\.\.\.|NEW INSIGHT/).length).toBeGreaterThan(0)
  })
})
