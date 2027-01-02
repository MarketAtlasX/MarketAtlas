import type { WatchlistAlertRule, WatchlistMarketQuote } from '../../types'

type Rule = Pick<WatchlistAlertRule, 'kind' | 'direction' | 'threshold' | 'percent_threshold' | 'is_active' | 'ticker'>

// Personal data stays in the tab. A current condition is distinct from a
// recorded server event, which requires an independently observed crossing.
export function personalCondition(rule: Rule, quote?: WatchlistMarketQuote): boolean | null {
  if (!rule.is_active || rule.kind === 'event_severity' || !quote || quote.symbol !== rule.ticker ||
      quote.status !== 'provider-backed' || quote.freshness !== 'live' || !quote.observed_at) return null
  const age = Date.now() - Date.parse(quote.observed_at)
  if (!Number.isFinite(age) || age < 0 || age >= 120000) return null
  if (rule.kind === 'percent_move') {
    const move = quote.change_percent
    const threshold = rule.percent_threshold
    if (move == null || threshold == null) return null
    if (rule.direction === 'above') return move >= threshold
    if (rule.direction === 'below') return move <= -threshold
    return Math.abs(move) >= threshold
  }
  if (quote.price == null || rule.threshold == null) return null
  const below = rule.direction ? rule.direction === 'below' : rule.kind === 'stop_loss'
  return below ? quote.price <= rule.threshold : quote.price >= rule.threshold
}
