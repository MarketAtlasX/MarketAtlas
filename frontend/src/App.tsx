import { lazy, Suspense } from 'react'
import { Routes, Route, Navigate } from 'react-router-dom'
import LandingPage from './features/landing/LandingPage'

const WorldCommandCenter = lazy(() => import('./features/world-command/WorldCommandCenter'))
const MarketsPage = lazy(() => import('./features/markets/MarketsPage'))
const GraphPage = lazy(() => import('./features/graph-analysis/GraphPage'))
const SimulatorPage = lazy(() => import('./features/scenario-simulator/SimulatorPage'))
const MemoryPage = lazy(() => import('./features/world-memory/MemoryPage'))
const ProfilePage = lazy(() => import('./features/profile/ProfilePage'))
const AtlasPage = lazy(() => import('./assistant/AtlasPage'))
const AppLayout = lazy(() => import('./components/AppLayout'))
const AuthPage = lazy(() => import('./features/auth/AuthPage'))
const ProtectedShell = lazy(() => import('./auth/ProtectedShell'))

const PublicWorkspace = lazy(() => import('./auth/ProtectedShell').then(m => ({ default: m.WorkspaceProviders })))

export default function App() {
  return (
    <Suspense fallback={<div role="status" className="grid h-dvh place-items-center text-sm text-[var(--text-mid)]">Loading MarketAtlas…</div>}>
    <Routes>
      {/* Public entryway */}
      <Route path="/" element={<LandingPage />} />

      {import.meta.env.MODE === 'publicweb' ? <Route element={<PublicWorkspace />}>
        <Route path="/dashboard" element={<AppLayout><WorldCommandCenter /></AppLayout>} />
        <Route path="/atlas" element={<AppLayout><AtlasPage /></AppLayout>} />
        <Route path="/memory" element={<AppLayout><MemoryPage /></AppLayout>} />
        <Route path="*" element={<Navigate to="/dashboard" replace />} />
      </Route> : <>
      <Route path="/login" element={<AuthPage mode="login" />} />
      <Route path="/register" element={<AuthPage mode="register" />} />

      {/* Protected workspace — all providers scoped here */}
      <Route element={<ProtectedShell />}>
        <Route path="/dashboard" element={<AppLayout><WorldCommandCenter /></AppLayout>} />
        <Route path="/markets" element={<AppLayout><MarketsPage /></AppLayout>} />
        <Route path="/graph" element={<AppLayout><GraphPage /></AppLayout>} />
        <Route path="/simulator" element={<AppLayout><SimulatorPage /></AppLayout>} />
        <Route path="/memory" element={<AppLayout><MemoryPage /></AppLayout>} />
        <Route path="/atlas" element={<AppLayout><AtlasPage /></AppLayout>} />
        <Route path="/profile" element={<AppLayout><ProfilePage /></AppLayout>} />
      </Route>

      <Route path="*" element={<Navigate to="/" replace />} />
    </>}
    </Routes>
    </Suspense>
  )
}
