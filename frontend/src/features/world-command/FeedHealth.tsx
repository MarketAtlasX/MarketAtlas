import { useEffect, useState } from 'react'

interface FeedResult {
  status: string
  received?: number
  errors?: number
  inserted?: number
  latest?: string
}
interface Health {
  providers: Record<string, FeedResult>
  checked_at?: string
  overdue: boolean
}

export default function FeedHealth() {
  const [state, setState] = useState<Health | null>()
  useEffect(() => {
    let active = true
    const load = async () => {
      try {
        const res = await fetch('/api/refresh/status', { signal: AbortSignal.timeout(25000) })
        if (!res.ok) throw new Error()
        const data = await res.json()
        if (!data.providers) throw new Error()
        if (active) setState(data)
      } catch { if (active) setState(null) }
    }
    void load()
    const timer = setInterval(load, 300000)
    return () => { active = false; clearInterval(timer) }
  }, [])
  const feeds = Object.entries(state?.providers ?? {})
  const count = feeds.filter(([, f]) => (f.received ?? 0) > (f.errors ?? 0) || f.inserted).length
  const label = state === undefined ? 'Checking' : !state ? 'No status' : state.overdue ? 'Overdue' : count + '/' + feeds.length + ' feeds'
  return <details className="relative z-50 font-mono text-[10px]">
    <summary className="cursor-pointer whitespace-nowrap uppercase text-[var(--accent)]">{label}</summary>
    <div className="absolute right-0 top-7 w-[min(285px,80vw)] space-y-2 rounded-lg border border-[var(--line)] bg-[var(--bg-raised)] p-3 shadow-xl">
      <p>Last completed check · {state?.checked_at ? new Date(state.checked_at).toLocaleString() : 'Unavailable'}</p>
      {feeds.map(([name, feed]) => <div key={name} className="flex justify-between gap-2">
        <span>{name}</span>
        <span className={feed.status === 'failed' || feed.errors ? 'text-[var(--warning)]' : 'text-[var(--text-mid)]'}>
          {feed.status === 'failed' ? 'Unavailable' : feed.status === 'empty' ? 'Empty' :
            (feed.received == null ? '' : feed.received + ' read · ') + feed.inserted + ' added'}
          {!!feed.errors && ' · ' + feed.errors + ' errors'}
        </span>
      </div>)}
      <p className="text-[var(--text-mid)]">Checks run every 15 minutes. Story ages use publisher timestamps. A successful check can return older or duplicate reports.</p>
    </div>
  </details>
}
