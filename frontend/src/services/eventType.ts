import type { LiveEventType } from '../types'

const EVENT_TYPE_MAP: Record<string, LiveEventType> = {
  conflict: 'conflict',
  military_conflict: 'military',
  military: 'military',
  sanction: 'sanction',
  election: 'election',
  trade_policy: 'trade',
  trade: 'trade',
  diplomatic: 'diplomatic',
  diplomatic_tension: 'diplomatic',
  geopolitical: 'geopolitical',
  economic_data: 'economic',
  economic: 'economic',
  corporate: 'economic',
  regulatory: 'economic',
  regulatory_change: 'economic',
  natural_disaster: 'natural',
  natural: 'natural',
  market_moving: 'market',
  market_move: 'market',
  market: 'market',
}

const SEVERITY_LABELS: Record<string, number> = { low: 2, medium: 5, high: 8, critical: 10 }

export function normalizeSeverity(value: unknown): number | null {
  if (typeof value === 'number' && Number.isFinite(value)) {
    return Math.max(1, Math.min(10, Math.round(value)))
  }
  if (typeof value === 'string') {
    const trimmed = value.trim().toLowerCase()
    if (Object.hasOwn(SEVERITY_LABELS, trimmed)) return SEVERITY_LABELS[trimmed]
    if (trimmed) {
      const parsed = Number(trimmed)
      if (Number.isFinite(parsed)) return Math.max(1, Math.min(10, Math.round(parsed)))
    }
  }
  return null
}

export function mapEventType(subType: unknown, eventType: unknown): LiveEventType {
  const fromSub = typeof subType === 'string' ? EVENT_TYPE_MAP[subType.trim().toLowerCase()] : undefined
  if (typeof fromSub === 'string') return fromSub
  const fromEvent = typeof eventType === 'string' ? EVENT_TYPE_MAP[eventType.trim().toLowerCase()] : undefined
  return typeof fromEvent === 'string' ? fromEvent : 'other'
}
