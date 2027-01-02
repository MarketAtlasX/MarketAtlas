import { useEffect, useState } from 'react'
import { connect, connected, disconnect, personalQuote } from '../../api/personalQuotes'
import type { WatchlistMarketQuote } from '../../types'

export default function PersonalPrice({ symbol }: { symbol: string }) {
  const [enabled, setEnabled] = useState(connected)
  const [quote, setQuote] = useState<WatchlistMarketQuote>()
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  useEffect(() => {
    if (!enabled) return
    const controller = new AbortController()
    const refresh = async () => {
      if (document.hidden) return
      try {
        const value = await personalQuote(symbol, undefined, controller.signal)
        if (!controller.signal.aborted) { setQuote(value); setError('') }
      } catch (err) {
        if (!controller.signal.aborted) { setQuote(undefined); setError(err instanceof Error ? err.message : 'Quote unavailable') }
      }
    }
    void refresh()
    const timer = window.setInterval(refresh, 30000)
    document.addEventListener('visibilitychange', refresh)
    return () => { controller.abort(); clearInterval(timer); document.removeEventListener('visibilitychange', refresh) }
  }, [symbol, enabled])

  return <section className="rounded-lg border border-[var(--line)] bg-[var(--bg-raised)] p-4 text-xs leading-relaxed text-[var(--text-mid)]">
    <h2 className="mb-2 font-semibold text-[var(--text-hi)]">Personal US stock quotes</h2>
    {enabled ? <>
      {quote?.symbol === symbol && <div>
        <strong className="text-xl text-[var(--text-hi)]">{symbol} ${quote.price?.toFixed(2)}</strong> {quote.change_percent?.toFixed(2)}%
        <p>Finnhub · Last trade {new Date(quote.observed_at!).toLocaleString()}</p>
        <p>Refreshes every 30 seconds. Prices can be stale outside market hours.</p>
      </div>}
      <button className="mt-2 underline" onClick={() => { disconnect(); setEnabled(false); setQuote(undefined); setError('') }}>Disconnect Finnhub</button>
    </> : <form onSubmit={async event => {
      event.preventDefault()
      const form = event.currentTarget
      setBusy(true)
      try {
        await connect(String(new FormData(form).get('token')))
        form.reset(); setEnabled(true); setError('')
      } catch (err) { setError(err instanceof Error ? err.message : 'Unable to connect') }
      finally { setBusy(false) }
    }}>
      <p>For personal use, connect your <a href="https://finnhub.io/dashboard" target="_blank" rel="noopener noreferrer" className="underline text-[var(--accent)]">free Finnhub key</a>. Your browser sends it directly to Finnhub. Refreshing this page clears the key.</p>
      <input type="password" autoComplete="off" name="token" required aria-label="Finnhub API key" placeholder="Finnhub API key" className="my-2 w-full rounded border border-[var(--line)] bg-transparent p-2" />
      <button disabled={busy} className="rounded bg-[var(--accent)] px-3 py-2 text-black">{busy ? 'Checking…' : 'Connect quotes'}</button>
    </form>}
    {error && <p role="alert" className="pt-2 text-[var(--warning)]">{error}</p>}
  </section>
}
