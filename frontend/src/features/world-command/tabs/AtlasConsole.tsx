import { useEffect, useRef, useState } from 'react'
import { ArrowUp, LoaderCircle, Orbit, Trash2 } from 'lucide-react'
import { useAssistantState } from '../../../assistant/state/AssistantStateContext'
import { useAtlasStore } from '../../../stores/AtlasStore'
import EvidenceStatusBadge from '../../evidence/EvidenceStatusBadge'

export default function AtlasConsole() {
  const { messages, submit, pending, progress, clear } = useAssistantState()
  const { state: { evidence, executionSteps } } = useAtlasStore()
  const [ai, setAI] = useState(false)
  const [query, setQuery] = useState('')
  const history = useRef<HTMLDivElement>(null)
  const input = useRef<HTMLInputElement>(null)
  const active = executionSteps.find(step => step.status === 'active')
  const suggestions = ai ? ['Summarize recent headlines', 'Explain how rates affect stocks'] : ['Focus on Taiwan', 'Brief my watchlist', 'Show NVIDIA']
  if (!ai && evidence.observation) suggestions.unshift('Explain the selected evidence')

  useEffect(() => {
    if (history.current) history.current.scrollTop = history.current.scrollHeight
  }, [messages, pending])

  return (
    <section className="flex h-full flex-col overflow-hidden rounded-lg border border-[var(--line)] bg-[var(--bg-raised)]">
      <header className="flex items-center gap-3 border-b border-[var(--line)] px-4 py-2 text-xs">
        <Orbit size={17} className="text-[var(--accent)]" />
        <strong className="tracking-widest">ATLAS</strong>
        {evidence.status === 'ready' && evidence.observation && <>
          <span className="truncate">{evidence.selection}</span>
          <EvidenceStatusBadge status={evidence.observation.status} />
        </>}
        {messages.length > 0 && <button onClick={clear} disabled={pending} aria-label="Clear conversation"
          className="ml-auto text-[var(--text-mid)] hover:text-white"><Trash2 size={15} /></button>}
      </header>
      {import.meta.env.MODE === 'hosted' && <div className="border-b border-[var(--line)] px-4 py-2 text-xs">
        <label className="flex cursor-pointer items-center gap-2 text-[var(--accent)]">
          <input type="checkbox" checked={ai} disabled={pending} onChange={e => setAI(e.target.checked)} />
          Ask AI · On this device
        </label>
        <p className="mt-1 leading-relaxed text-[var(--text-mid)]">{ai
          ? 'First question downloads SmolLM2 and its runtime (about 175 MB). Questions stay on this device. Answers can be wrong.'
          : 'Commands work immediately. Optional AI downloads about 175 MB on first use.'}</p>
      </div>}
      <div ref={history} role="log" aria-label="ATLAS conversation" className="min-h-0 flex-1 space-y-4 overflow-y-auto p-4 text-sm">
        {!messages.length && <div className="flex min-h-full flex-col items-center justify-center gap-3 text-center">
          <h2 className="font-medium">What would you like to explore?</h2>
          <div className="flex flex-wrap justify-center gap-2">
            {suggestions.map(text => <button key={text} type="button" onClick={() => { setQuery(text); input.current?.focus() }}
              className="rounded-full border border-[var(--line-strong)] px-3 py-1.5 text-xs text-[var(--text-mid)] hover:border-[var(--accent)] hover:text-white">{text}</button>)}
          </div>
        </div>}
        {messages.map((message, index) => (
          <article key={index} className="space-y-1.5">
            <div className="flex gap-3 text-[11px] font-semibold tracking-wide text-[var(--accent)]">
              {message.role}
              <span className="font-normal text-[var(--text-lo)]">{message.source}</span>
            </div>
            <p className="whitespace-pre-wrap leading-relaxed [overflow-wrap:anywhere]">{message.text}</p>
            {message.sources?.map((url, i) => <a key={i} href={url} rel="noopener noreferrer" target="_blank"
              className="mr-3 inline-block text-xs text-[var(--accent)] underline">[{i + 1}] {url.split('/')[2]}</a>)}
          </article>
        ))}
        {pending && <div role="status" className="flex items-center gap-2 text-xs text-[var(--accent)]">
          <LoaderCircle className="animate-spin" size={15} /> {progress || active?.label || 'Working on your request…'}
        </div>}
      </div>
      <form className="m-2 flex items-center gap-2 rounded-lg border border-[var(--line-strong)] bg-[var(--bg-panel)] p-2 pl-3 focus-within:border-[var(--accent)]"
        onSubmit={event => {
          event.preventDefault()
          if (!query.trim() || pending) return
          submit(query, false, ai)
          setQuery('')
        }}>
        <input ref={input} aria-label="Ask ATLAS" value={query} maxLength={2000} onChange={e => setQuery(e.target.value)}
          placeholder={ai ? 'Ask about markets or headlines' : 'Ask about the evidence or enter a command'} className="min-w-0 flex-1 text-sm outline-none" />
        <button aria-label="Send request" disabled={pending || !query.trim()}
          className="rounded-md bg-[var(--accent)] p-1.5 text-black disabled:opacity-35"><ArrowUp size={16} /></button>
      </form>
    </section>
  )
}
