import FeedHealth from './FeedHealth'
import { ChevronLeft, LogOut, Orbit, UserRound } from 'lucide-react'
import { useLocation, useNavigate } from 'react-router-dom'
import { useAuth } from '../../context/AuthContext'
import { useWorldStore } from '../../stores/WorldStore'
import StatusDot from '../../components/ui/StatusDot'
import { useClock, formatCommandTime } from '../../hooks/useClock'
import { riskColor } from '../../stores/WorldStore'
import { useAssistantState } from '../../assistant/state/AssistantStateContext'

export default function TopStatusBar() {
  const { state: worldState } = useWorldStore()
  const { user, logout } = useAuth()
  const location = useLocation()
  const navigate = useNavigate()
  const now = useClock()
  const risk = worldState.worldRisk
  const isDashboard = location.pathname === '/dashboard'
  const isProfile = location.pathname === '/profile'

  const handleLogout = () => {
    logout()
    navigate('/login', { replace: true })
  }

  const { overlayOpen, setOverlayOpen } = useAssistantState()

  const handleBack = () => {
    const idx = typeof window !== 'undefined' ? window.history.state?.idx : undefined
    if (typeof idx === 'number' && idx > 0) {
      navigate(-1)
      return
    }
    navigate('/dashboard')
  }

  return (
    <header className="h-14 shrink-0 flex items-center justify-between px-2 sm:px-5 border-b border-[var(--line)] bg-[var(--bg-raised)] relative z-20">
      <div className="flex items-center gap-1 lg:gap-3">
        <button
          type="button"
          onClick={() => navigate('/dashboard')}
          className="flex items-center gap-2 rounded border border-transparent px-2 py-1 -ml-2 text-left transition-colors hover:border-[rgba(56,232,255,0.18)] hover:bg-[rgba(56,232,255,0.08)]"
          title="Go to dashboard"
          aria-label="Go to dashboard"
        >
          <span className="h-2.5 w-2.5 bg-[var(--accent)]" />
          <span className="text-[11px] sm:text-[13px] font-semibold tracking-[0.22em] text-[var(--text-hi)]">
            MARKET<span className="text-[var(--accent)] text-glow">ATLAS</span>
          </span>
        </button>
        {!isDashboard && (
          <button
            type="button"
            onClick={handleBack}
            className="hidden sm:flex items-center gap-1.5 rounded border border-[var(--line)] bg-[rgba(6,12,18,0.72)] px-2.5 py-1.5 text-[10px] font-mono uppercase tracking-[0.16em] text-[var(--text-mid)] transition-colors hover:border-[rgba(56,232,255,0.3)] hover:text-[var(--accent)]"
            title="Go back"
          >
            <ChevronLeft size={12} />
            Back
          </button>
        )}
        <span className="hidden xl:inline text-[10px] uppercase tracking-[0.16em] text-[var(--text-lo)] font-mono">
          Geopolitical Intelligence
        </span>
      </div>

      <div className="flex items-center gap-1 lg:gap-3">
        {import.meta.env.MODE === 'hosted' ? <FeedHealth /> : worldState.dataMode === 'live' ? (
          <div className="hidden md:flex items-center gap-2 px-2.5 py-1.5 border border-[rgba(46,230,168,0.3)] bg-[rgba(46,230,168,0.06)]">
            <StatusDot tone="positive" />
            <span className="text-[11px] font-semibold tracking-[0.2em] text-[var(--positive)]">EVENT FEED</span>
          </div>
        ) : (
          <div
            className="hidden md:flex items-center gap-2 px-2.5 py-1.5 border border-[rgba(245,185,65,0.3)] bg-[rgba(245,185,65,0.06)]"
            title="No live feed connected — showing offline simulated data"
          >
            <StatusDot tone="warning" pulse={false} />
            <span className="text-[11px] font-semibold tracking-[0.2em] text-[var(--warning)]">SIMULATED</span>
          </div>
        )}

        <div className="hidden lg:flex items-center gap-2 px-2.5 py-1.5 border border-[var(--line)]">
          <span className="text-[10px] uppercase tracking-[0.15em] text-[var(--text-mid)]">World Risk</span><span className="text-[9px] text-[var(--warning)]">{risk.modeled ? 'MODEL' : 'SAMPLE'}</span>
          <span
            className="font-mono text-sm font-bold"
            style={{ color: riskColor(risk.score), textShadow: `0 0 10px ${riskColor(risk.score)}55` }}
          >
            {risk.score.toFixed(1)}
          </span>
          <span className="text-[9px] uppercase tracking-widest" style={{ color: riskColor(risk.score) }}>
            {risk.level}
          </span>
        </div>

        <div className="hidden lg:flex items-center gap-2 font-mono text-[11px] text-[var(--text-mid)]">
          <StatusDot tone="accent" pulse={false} />
          <span>{formatCommandTime(now).toUpperCase()}</span>
        </div>

         {import.meta.env.MODE === 'publicweb' ? <button onClick={() => navigate('/')} className="text-xs text-[var(--accent)]">Public view</button> : (
        <div className="flex items-center gap-2">
          <button
            type="button"
            onClick={() => navigate('/profile')}
            title={user ? `Signed in as ${user.email} — open profile` : 'Open profile'}
            aria-label="Open profile"
            aria-current={isProfile ? 'page' : undefined}
            className={`flex items-center gap-2 border px-2.5 py-1.5 transition-colors ${
              isProfile
                ? 'border-[rgba(56,232,255,0.4)] bg-[rgba(56,232,255,0.1)]'
                : 'border-[var(--line)] bg-[rgba(6,12,18,0.72)] hover:border-[rgba(56,232,255,0.3)]'
            }`}
          >
            <span className="flex h-4 w-4 items-center justify-center rounded-full bg-[rgba(56,232,255,0.15)] text-[8px] font-bold text-[var(--accent)]">
              {(user?.display_name?.trim()?.[0] ?? 'A').toUpperCase()}
            </span>
            <span
              className={`hidden max-w-[140px] truncate text-[10px] font-mono uppercase tracking-[0.14em] sm:inline ${
                isProfile ? 'text-[var(--accent)]' : 'text-[var(--text-mid)]'
              }`}
            >
              {user?.display_name ?? 'Operator'}
            </span>
            <UserRound size={12} className={isProfile ? 'text-[var(--accent)]' : 'text-[var(--text-lo)]'} />
          </button>
          <button
            type="button"
            onClick={handleLogout}
            title="Sign out"
            aria-label="Sign out"
            className="rounded border border-transparent p-1.5 text-[var(--text-lo)] transition-colors hover:border-[rgba(255,77,94,0.3)] hover:bg-[rgba(255,77,94,0.08)] hover:text-[var(--critical)]"
          >
            <LogOut size={13} />
          </button>
        </div>

        )}
        <button type="button" onClick={() => setOverlayOpen(!overlayOpen)}
          aria-label={overlayOpen ? 'Close Atlas AI' : 'Open Atlas AI'}
          aria-expanded={overlayOpen}
          className="flex items-center gap-2 rounded-md border border-[var(--accent-dim)] bg-[var(--accent-soft)] px-3 py-2 text-xs font-medium text-[var(--accent)] hover:brightness-125">
          <Orbit size={15} />
          <span className="hidden sm:inline">Ask ATLAS</span>
        </button>
      </div>
    </header>
  )
}
