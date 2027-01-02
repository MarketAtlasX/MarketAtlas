import { useEffect, useState } from 'react'
import { useSearchParams } from 'react-router-dom'
import NavigationRail from './NavigationRail'
import IntelligencePanel from './IntelligencePanel'
import PredictionSpace from '../prediction-space/PredictionSpace'
import EvidencePanel from '../evidence/EvidencePanel'
import { useLiveEvidenceRefresh } from '../evidence/useLiveEvidenceRefresh'
import AgentStatusMatrix from './AgentStatusMatrix'
import CommandConsole, { type ConsoleTab } from './CommandConsole'
import HolographicGlobe, { type GlobeMode } from '../globe/HolographicGlobe'
import { useWorldStore } from '../../stores/WorldStore'
import { useLiveWorldSocket } from '../../services/websocket/useLiveWorldSocket'
import Tabs from '../../components/ui/Tabs'
import { decodeReplayIntent } from '../world-memory/replayOnGlobe'
import type { VisualizationIntent } from '../globe/visualizationIntent'
import { intelligenceBus } from '../../services/intelligenceBus'
import { useAtlasStore, type AtlasLayer } from '../../stores/AtlasStore'
import type { LiveEvent } from '../../types'

const GLOBE_MODES: { key: GlobeMode; label: string }[] = [
  { key: 'world', label: 'WORLD' },
  { key: 'risk', label: 'RISK' },
  { key: 'supply', label: 'SUPPLY' },
  { key: 'map', label: 'MAP' },
  { key: 'events', label: 'EVENTS' },
]

const GLOBE_PARAMS: Record<string, GlobeMode> = {
  world: 'world',
  risk: 'risk',
  supply: 'supply',
  map: 'map',
  events: 'events',
}

function tabFromParam(p: string | null): ConsoleTab {
  if (p === 'events' || p === 'propagation' || p === 'analysis' || p === 'memory' || p === 'command') return p
  return 'events'
}

/** The right-rail surfaces, shown one at a time to keep the workspace calm. */
type RailTab = 'evidence' | 'prediction' | 'intelligence' | 'agents'

export default function WorldCommandCenter() {
  const [searchParams] = useSearchParams()
  const [mode, setMode] = useState<GlobeMode>('world')
  const [consoleTab, setConsoleTab] = useState<ConsoleTab>(() => tabFromParam(searchParams.get('tab')))
  const [replayIntent, setReplayIntent] = useState<VisualizationIntent | null>(() => decodeReplayIntent(searchParams.get('replay')))
  const [focusedEvent, setFocusedEvent] = useState<LiveEvent | null>(null)
  const [railTab, setRailTab] = useState<RailTab>('evidence')
  const { state, selectEntity } = useWorldStore()
  const { update } = useAtlasStore()
  const { state: atlasState } = useAtlasStore()

  // Fetch canonical evidence for the committed globe selection (never on hover)
  // and keep it refreshed in place while the selection is unchanged. New backend
  // WebSocket events that affect the selected entity trigger the same in-place
  // refresh, so globe → evidence → ATLAS react without a page reload.
  const activeEvent = focusedEvent?.title === atlasState.selectedEvent && atlasState.selectedCountry === state.selectedEntity ? focusedEvent : null
  const { refresh: refreshEvidence, onLiveEvent } = useLiveEvidenceRefresh(state.selectedEntity || activeEvent?.title.slice(0, 200) || null, {
    eventId: activeEvent?.provenance === 'live' ? activeEvent.id : undefined,
  })
  useLiveWorldSocket({ onLiveEvent })

  useEffect(() => {
    const t = searchParams.get('tab')
    setConsoleTab(tabFromParam(t))
  }, [searchParams])

  useEffect(() => {
    const g = searchParams.get('globe')
    if (g && g in GLOBE_PARAMS) setMode(GLOBE_PARAMS[g])
  }, [searchParams])

  useEffect(() => {
    const nextReplay = decodeReplayIntent(searchParams.get('replay'))
    setReplayIntent(nextReplay)
    if (nextReplay?.focus?.[0]) {
      selectEntity(nextReplay.focus[0])
    } else if (nextReplay && nextReplay.mode !== 'country' && nextReplay.mode !== 'region') {
      selectEntity(null)
    }
  }, [searchParams, selectEntity])

  const showAgents = searchParams.get('tab') === 'agents'

  useEffect(() => {
    setRailTab(showAgents ? 'agents' : 'evidence')
  }, [showAgents])

  const railTabs: { key: RailTab; label: string }[] = [
    { key: 'evidence', label: 'EVIDENCE' },
    { key: 'prediction', label: 'PREDICTION' },
    { key: 'intelligence', label: 'INTELLIGENCE' },
    ...(showAgents ? [{ key: 'agents' as RailTab, label: 'AGENTS' }] : []),
  ]

  useEffect(() => {
    return intelligenceBus.subscribe(event => {
      if (event.type === 'ENTITY_SELECTED' && event.payload?.entity) {
        selectEntity(event.payload.entity)
      } else if (event.type === 'GLOBE_INTENT' && event.payload?.intent) {
        setReplayIntent(event.payload.intent)
      } else if (event.type === 'TAB_SWITCH' && event.payload?.tab) {
        setConsoleTab(tabFromParam(event.payload.tab))
      }
    })
  }, [selectEntity])

  // The single globe selection/focus path: commits the world selection, points
  // the Evidence panel at it, and emits the shared selection event. Both manual
  // globe clicks and Live Event timeline clicks funnel through here.
  const focusEntity = (entity: string, eventTitle: string | null = null) => {
    selectEntity(entity)
    update({ selectedCountry: entity, selectedCity: null, selectedEvent: eventTitle, highlightedEntities: [entity], openPanel: 'evidence', execution: 'idle' })
    setReplayIntent(null)
    setConsoleTab('events')
    setRailTab('evidence')
    intelligenceBus.emit('ENTITY_SELECTED', { entity })
  }

  const handleGlobeSelect = (entity: string) => {
    setFocusedEvent(null)
    focusEntity(entity)
  }

  const handleSelectEvent = (event: LiveEvent) => {
    const entity = event.country?.trim() || event.countryCode?.trim()
    setFocusedEvent(event)
    if (entity) {
      focusEntity(entity, event.title)
    } else {
      selectEntity(null)
      update({ selectedCountry: null, selectedEvent: event.title, selectedCompany: null, highlightedEntities: [] })
      setRailTab('evidence')
    }
  }

  return (
    <div className="h-full w-full flex flex-col bg-command overflow-hidden">
      <main className="command-workspace flex flex-1 min-h-0">
        <NavigationRail />

        <section className="flex-1 relative min-w-0 flex flex-col">
          <div className="flex-1 relative min-h-0">
            <HolographicGlobe mode={mode} intentOverride={replayIntent ?? undefined} onSelect={handleGlobeSelect} />
            <div className="absolute top-4 left-4 z-10 pointer-events-none select-none">
              <h2 className="text-sm font-semibold tracking-wide text-[var(--text-hi)] drop-shadow">
                WORLD COMMAND CENTER
              </h2>
              <p className="text-[11px] font-mono text-[var(--text-mid)] mt-0.5">
                {state.selectedEntity ? `FOCUS :: ${state.selectedEntity.toUpperCase()}` : 'SELECT A NODE TO INSPECT'}
              </p>
            </div>
            {['planning', 'executing'].includes(atlasState.execution) && (
              <div className="absolute left-4 bottom-4 z-20 w-64 rounded-md border border-[rgba(56,232,255,0.25)] bg-[rgba(4,8,14,0.88)] px-3 py-2 backdrop-blur-md font-mono">
                <div className="flex items-center justify-between text-[10px] tracking-[0.16em] text-[var(--accent)]">
                  <span>ATLAS · {atlasState.execution.toUpperCase()}</span>
                  <span>{atlasState.executionSteps.filter(step => step.status === 'complete').length}/{atlasState.executionSteps.length}</span>
                </div>
                <div className="mt-1.5 space-y-1">
                  {(atlasState.executionSteps.length > 0 ? atlasState.executionSteps.map(step => ({ ...step, displayStatus: step.status })) : atlasState.actionHistory.slice(-4).map((label, index) => ({ id: `${index}-${label}`, label, displayStatus: 'complete' as const }))).slice(-4).map(step => (
                    <div key={step.id} className={`text-[11px] ${step.displayStatus === 'active' ? 'text-[var(--text-hi)]' : step.displayStatus === 'complete' ? 'text-[var(--positive)]' : 'text-[var(--text-lo)]'}`}>
                      {step.displayStatus === 'complete' ? '✓' : step.displayStatus === 'active' ? '→' : '·'} {step.label}
                    </div>
                  ))}
                </div>
              </div>
            )}
            {atlasState.latestEvidence && railTab !== 'evidence' && (
              <div className="absolute right-4 bottom-4 z-20 rounded border border-[var(--line)] bg-[rgba(4,8,14,0.82)] px-2.5 py-1.5 font-mono text-[10px] text-[var(--text-mid)] backdrop-blur-md">
                <span className={atlasState.latestEvidence.status === 'live' ? 'text-[var(--positive)]' : atlasState.latestEvidence.status === 'unavailable' ? 'text-[var(--warning)]' : 'text-[var(--text-mid)]'}>
                  {atlasState.latestEvidence.status.toUpperCase()}
                </span>
                <span className="mx-1.5 text-[var(--text-lo)]">·</span>
                {atlasState.latestEvidence.freshness.toUpperCase()}
                {atlasState.latestEvidence.source ? ` · ${atlasState.latestEvidence.source}` : ''}
              </div>
            )}
            <div className="absolute top-4 right-4 z-10 max-w-[calc(100%-2rem)] bg-[var(--bg-raised)] rounded-lg">
              <Tabs items={GLOBE_MODES as any} value={mode} onChange={v => {
                setReplayIntent(null)
                setMode(v as GlobeMode)
                update({ activeLayer: (v === 'risk' ? 'risk' : v === 'supply' ? 'supply-chain' : v === 'events' ? 'events' : v === 'map' ? 'world' : 'world') as AtlasLayer })
              }} />
            </div>
            {(state.selectedEntity || activeEvent) && (
              <button
                onClick={() => { selectEntity(null); setFocusedEvent(null); update({ selectedEvent: null, selectedCountry: null }) }}
                className="absolute bottom-3 left-1/2 -translate-x-1/2 z-10 rounded-full border border-[rgba(56,232,255,0.3)] bg-[rgba(6,12,18,0.85)] px-3 py-1 text-[10px] font-mono tracking-wider text-[var(--accent)] hover:bg-[rgba(56,232,255,0.12)] transition-colors"
              >
                ✕ CLEAR FOCUS
              </button>
            )}
          </div>
          <CommandConsole
            key={searchParams.toString()}
            initialTab={consoleTab}
            onSelectEvent={handleSelectEvent}
            evidence={atlasState.evidence}
            selectedEvent={atlasState.selectedEvent}
            onSelectEntity={handleGlobeSelect}
          />
        </section>

        <aside className="w-[342px] shrink-0 border-l border-[var(--line)] bg-[rgba(4,8,12,0.7)] backdrop-blur-md flex flex-col overflow-hidden">
          <div className="shrink-0 px-2 pt-2">
            <Tabs items={import.meta.env.MODE === 'publicweb' ? railTabs.filter(t => t.key === 'evidence') : railTabs} value={railTab} onChange={v => setRailTab(v as RailTab)} />
          </div>
          <div className="flex-1 min-h-0 overflow-y-auto">
            {railTab === 'evidence' && (
              <EvidencePanel
                evidence={atlasState.evidence}
                onSelectEntity={handleGlobeSelect}
                onRefresh={refreshEvidence}
                onAskAtlas={selection => {
                  setConsoleTab('command')
                  intelligenceBus.emit('EVIDENCE_ASK', {
                    selection,
                    evidenceRequest: true,
                    query: `Explain the selected evidence for ${selection}: its sources, impacts, market observations, and causal links.`,
                  })
                }}
              />
            )}
            {railTab === 'evidence' && atlasState.evidence.status === 'idle' && (
              <div className="mx-4 border-t border-[var(--line)] py-5">
                <h3 className="mb-3 flex items-center justify-between text-sm font-semibold">
                  Recent reports
                  <span className="font-mono text-[10px] uppercase text-[var(--accent)]">{state.dataMode === 'live' ? 'Event feed' : 'Simulated'}</span>
                </h3>
                {state.events.slice(0, 5).map(event => (
                  <button key={event.id} onClick={() => handleSelectEvent(event)}
                    className="group flex w-full flex-col gap-1.5 border-b border-[var(--line)] py-3 text-left">
                    <span className="font-mono text-[10px] uppercase tracking-wide text-[var(--text-lo)]">
                      {event.country || event.countryCode || 'Unlocated'} · {event.type}
                    </span>
                    <span className="line-clamp-2 text-[13px] leading-5 text-[var(--text-hi)] group-hover:text-[var(--accent)]">{event.title}</span>
                  </button>
                ))}
              </div>
            )}
            {railTab === 'prediction' && <PredictionSpace selectedEntity={state.selectedEntity} />}
            {railTab === 'intelligence' && <IntelligencePanel />}
            {railTab === 'agents' && <AgentStatusMatrix />}
          </div>
        </aside>
      </main>
    </div>
  )
}
