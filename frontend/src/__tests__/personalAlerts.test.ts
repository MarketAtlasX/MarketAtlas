import { expect, it } from 'vitest'
import { personalCondition } from '../features/profile/personalAlerts'

const item = { ticker: 'AAPL', is_active: true, threshold: 100 }
const quote = { symbol: 'AAPL', status: 'provider-backed' as const, freshness: 'live', price: 99,
  change_percent: -3, observed_at: new Date().toISOString(), limitations: [] }

it('checks price and signed daily moves on the selected symbol', () => {
  expect(personalCondition({ ...item, kind: 'target_price' }, quote)).toBe(false)
  expect(personalCondition({ ...item, kind: 'stop_loss' }, quote)).toBe(true)
  const move = { ...item, kind: 'percent_move' as const, percent_threshold: 3 }
  expect(personalCondition(move, quote)).toBe(true)
  expect(personalCondition({ ...move, direction: 'above' }, quote)).toBe(false)
  expect(personalCondition({ ...move, direction: 'below' }, quote)).toBe(true)
})

it('skips old prices, inactive rules, event rules and other symbols', () => {
  const rule = { ...item, kind: 'stop_loss' as const }
  expect(personalCondition(rule, { ...quote, observed_at: new Date(0).toISOString() })).toBeNull()
  expect(personalCondition(rule, { ...quote, symbol: 'NVDA' })).toBeNull()
  expect(personalCondition({ ...rule, is_active: false }, quote)).toBeNull()
  expect(personalCondition({ ...rule, kind: 'event_severity' }, quote)).toBeNull()
})
