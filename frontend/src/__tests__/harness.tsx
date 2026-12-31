import type { ReactNode } from 'react'
import { MemoryRouter } from 'react-router-dom'
import { AuthProvider } from '../context/AuthContext'
import { WorldProvider } from '../stores/WorldStore'
import { AtlasProvider } from '../stores/AtlasStore'
import { AssistantStateProvider } from '../assistant/state/AssistantStateContext'

export function withProviders(ui: ReactNode, initialEntries?: string[]): ReactNode {
  return (
    <MemoryRouter initialEntries={initialEntries}>
      <AuthProvider>
        <WorldProvider>
          <AtlasProvider>
            <AssistantStateProvider>
              {ui}
            </AssistantStateProvider>
          </AtlasProvider>
        </WorldProvider>
      </AuthProvider>
    </MemoryRouter>
  )
}
