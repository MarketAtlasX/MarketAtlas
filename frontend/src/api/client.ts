import axios from 'axios'
import { clearToken, getToken } from '../auth/storage'

let backendAvailable: boolean | null = null
let backendCheckedAt = 0
let checkingBackend = false
let checkQueue: Array<(v: boolean) => void> = []

// Re-check backend availability every 30 seconds
const HEALTH_CHECK_TTL = 30_000

export const api = axios.create({
  baseURL: '/api',
  timeout: 20000,
})

api.interceptors.request.use(async (config) => {
  try {
    const token = getToken()
    if (token) config.headers.Authorization = `Bearer ${token}`
  } catch { /* stay token-less */ }
  return config
})

api.interceptors.response.use(
  (res) => res,
  async (error) => {
    // A 401 after an authenticated request means the JWT expired or was
    // revoked: drop the stale session and let the RequireAuth guard take the
    // user to /login on their next navigation. Never force a redirect mid-
    // request on public pages (e.g. a 401 from a captcha-protected auth call).
    if (error.response?.status === 401 && !error.config?.url?.includes('/auth/')) {
      if (getToken() && error.config?.headers?.Authorization === 'Bearer ' + getToken()) {
        clearToken()
        if (!window.location.pathname.startsWith('/login')) {
          window.location.assign('/login')
        }
      }
    }
    return Promise.reject(error)
  },
)

function checkBackend(): Promise<boolean> {
  // Invalidate cache after TTL so the app retries when backend comes online
  if (backendAvailable !== null && Date.now() - backendCheckedAt < HEALTH_CHECK_TTL) {
    return Promise.resolve(backendAvailable)
  }
  if (checkingBackend) {
    return new Promise(resolve => checkQueue.push(resolve))
  }
  checkingBackend = true
  const controller = new AbortController()
  const timeout = setTimeout(() => controller.abort(), 1000)
  return fetch('/api/health', { signal: controller.signal })
    .then(async r => {
      backendAvailable = r.ok && (await r.json()).status === "healthy"
      backendCheckedAt = Date.now()
      return backendAvailable
    })
    .catch(() => {
      backendAvailable = false
      backendCheckedAt = Date.now()
      return false
    })
    .finally(() => {
      clearTimeout(timeout)
      checkingBackend = false
      checkQueue.forEach(r => r(backendAvailable!))
      checkQueue = []
    })
}

export interface MarketSnapshot {
  symbol: string
  momentum: number
  volatility: number
  volume_status: string
}

export interface ImpactResult {
  composite_risk: number
  local_severity: number
  entity_count: number
  relations: Array<{ source: string; target: string; label: string }>
}

export interface Recommendation {
  action: 'BUY' | 'HOLD' | 'SELL'
  reason: string
  confidence: number
}

export interface AnalysisResult {
  snapshot: MarketSnapshot
  impact: ImpactResult
  recommendation: Recommendation
}

export interface PredictionScenario {
  scenario_name: 'Base' | 'Bull' | 'Bear' | 'Tail-Risk'
  probability: number
  time_horizon: string
  expected_outcome: string
  trigger_conditions: string[]
  market_implications: string
}

export interface HistoricalPattern {
  pattern_name: string
  description: string
  historical_precedent: string
  timeframe: string
  outcome_observed: string
  confidence: number
}

export interface GeopoliticalFactor {
  factor_name: string
  category: string
  fact_summary: string
  interpretation: string
  potential_impact: string
  severity: number
  uncertainty: string
}

export interface HistoricalAgentOutput {
  agent: string
  status: 'success' | 'degraded' | 'failed' | 'no_data'
  target: string
  analysis: string
  patterns: HistoricalPattern[]
  key_events: string[]
  trends: string[]
  risk_factors: string[]
  confidence: number
  uncertainties: string[]
  data_sources: string[]
  error: string | null
}

export interface GeopoliticalAgentOutput {
  agent: string
  status: 'success' | 'degraded' | 'failed' | 'no_data'
  target: string
  analysis: string
  key_developments: string[]
  geopolitical_factors: GeopoliticalFactor[]
  potential_impacts: string[]
  risk_factors: string[]
  confidence: number
  uncertainties: string[]
  data_sources: string[]
  error: string | null
}

export interface PredictionResult {
  data_status?: 'provider-backed' | 'stale' | 'degraded' | 'unavailable' | 'simulated'
  data_limitation?: string
  prediction_id: string
  target: string
  ticker: string | null
  entity_id: number | null
  prediction: string
  direction: 'BULLISH' | 'BEARISH' | 'NEUTRAL' | 'VOLATILE' | 'UNCERTAIN'
  confidence: number
  time_horizon: string
  supporting_factors: string[]
  contradictory_factors: string[]
  risk_factors: string[]
  alternative_scenarios: PredictionScenario[]
  assumptions: string[]
  uncertainties: string[]
  reasoning_summary: string
  evidence: Array<{ source: string; evidence: string; impact: string; confidence: number }>
  agent_contributions: Record<string, string>
  historical_output: HistoricalAgentOutput | null
  geopolitical_output: GeopoliticalAgentOutput | null
  created_at?: string
  key_drivers?: Array<{ factor: string; direction: 'positive' | 'negative'; magnitude: number }>
  agent_scores?: Record<string, number>
  related_countries?: string[]
  expected_return_pct?: number
  uncertainty_range?: number[]
  calibration_score?: number
  brier_score?: number
}

export interface PredictionOptions {
  timeHorizon?: 'short_term' | 'medium_term' | 'long_term'
  includeRaw?: boolean
}

export async function getPrediction(
  symbol: string,
  opts?: PredictionOptions,
): Promise<PredictionResult> {
  const params: Record<string, string> = {}
  if (opts?.timeHorizon) params.time_horizon = opts.timeHorizon
  if (opts?.includeRaw) params.include_raw = 'true'
  const { data } = await api.get<PredictionResult>(
    `/predict/ticker/${encodeURIComponent(symbol)}`,
    { params, timeout: 60000 },
  )
  return data
}

export async function analyze(text: string, symbol?: string): Promise<AnalysisResult> {
  const online = await checkBackend()
  if (!online) throw new Error('Market analysis unavailable: backend is offline')
  try {
    const { data } = await api.post<AnalysisResult>('/analyze', { text }, { timeout: 60000 })
    if (symbol) data.snapshot.symbol = symbol
    return data
  } catch {
    backendAvailable = false
    throw new Error('Market analysis unavailable: service request failed')
  }
}

export async function getHealth(): Promise<boolean> {
  return checkBackend()
}