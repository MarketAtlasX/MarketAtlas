import type { WatchlistMarketQuote } from '../types'

// Personal subscriptions stay in this tab and never pass through our API.
let key = ''
export const connected = () => Boolean(key)
export const disconnect = () => { key = '' }

export async function personalQuote(symbol: string, token = key, signal?: AbortSignal): Promise<WatchlistMarketQuote> {
  if (!token || !/^[A-Z][A-Z0-9.-]{0,14}$/.test(symbol)) throw new Error('Use a US stock symbol.')
  const url = new URL('https://finnhub.io/api/v1/quote')
  url.searchParams.set('symbol', symbol)
  url.searchParams.set('token', token)
  const response = await fetch(url, {
    credentials: 'omit', cache: 'no-store', redirect: 'error', referrerPolicy: 'no-referrer',
    signal: signal ? AbortSignal.any([signal, AbortSignal.timeout(9000)]) : AbortSignal.timeout(9000),
  })
  if (response.status === 429) throw new Error('Quote limit reached. Try again in one minute.')
  if (!response.ok) throw new Error('Finnhub rejected the request. Check your key and symbol.')
  const { c, t, d, dp, pc } = await response.json()
  if (!Number.isFinite(c) || c <= 0 || !Number.isFinite(t) || t <= 0) throw new Error('No quote for this symbol.')
  const age = Date.now() - t * 1000
  return {
    symbol, price: c, currency: 'USD', provider: 'Finnhub', status: 'provider-backed',
    change: Number.isFinite(d) ? d : null, change_percent: Number.isFinite(dp) ? dp : null,
    previous_close: Number.isFinite(pc) ? pc : null, observed_at: new Date(t * 1000).toISOString(),
    freshness: age >= 0 && age < 120000 ? 'live' : 'stale', limitations: [],
  }
}

export async function connect(token: string) {
  const candidate = token.trim()
  await personalQuote('AAPL', candidate)
  key = candidate
}
