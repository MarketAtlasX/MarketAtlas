import { createContext, useCallback, useContext, useEffect, useRef, useState, type ReactNode } from 'react'
import { closeDeviceAI, generateAnswer } from '../deviceAI'
import { useAtlasAgent } from '../agent/useAtlasAgent'
import { intelligenceBus } from '../../services/intelligenceBus'

interface Message {
  role: 'You' | 'ATLAS'
  text: string
  sources?: string[]
  source?: string
}

interface AssistantContextValue {
  overlayOpen: boolean
  setOverlayOpen: (open: boolean) => void
  messages: Message[]
  pending: boolean
  progress: string
  submit: (query: string, evidenceRequest?: boolean, allowAI?: boolean) => void
  clear: () => void
}

const AssistantStateContext = createContext<AssistantContextValue | null>(null)

export function AssistantStateProvider({ children }: { children: ReactNode }) {
  const [overlayOpen, setOverlayOpen] = useState(false)
  const [messages, setMessages] = useState<Message[]>([])
  const [pending, setPending] = useState(false)
  const [progress, setProgress] = useState('')
  useEffect(() => () => closeDeviceAI(), [])
  const busy = useRef(false)
  const { execute } = useAtlasAgent()

  const submit = useCallback(async (query: string, evidenceRequest = false, allowAI = false) => {
    const text = query.trim()
    if (!text || busy.current) return
    busy.current = true
    setPending(true)
    setMessages(previous => [...previous.slice(-18), { role: 'You', text }])
    try {
      if (allowAI && !evidenceRequest) {
        type Story = { title: string; source_urls?: { url: string }[] }
        const asksNews = /\b(news|headlines?|today|recent|latest|events?|current|updates?)\b/i.test(text)
        const payload = asksNews ? await fetch('/api/live-events?limit=40', { signal: AbortSignal.timeout(20000) })
          .then(r => r.ok ? r.json() : null).catch(() => null) : null
        const terms = text.toLowerCase().match(/[a-z]{4,}/g) ?? []
        const stories = (payload?.items ?? []) as Story[]
        const score = (item: Story) => terms.filter(t => item.title.toLowerCase().includes(t)).length
        const recent = stories.sort((a,b) => score(b) - score(a)).slice(0, 4)
        const headlines = recent.map((item, i) => '[' + (i + 1) + '] ' + item.title).join('\n')
        if (asksNews && !headlines) {
          setMessages(previous => [...previous, { role: 'ATLAS', text: 'No headlines available right now. Try again shortly.' }])
          return
        }
        const prompt = headlines ? 'Public headlines\n' + headlines + '\nQuestion\n' + text : text
        let answer: string
        let source = headlines ? 'On-device AI · Verify with sources' : 'On-device AI · Unverified'
        try {
          answer = await generateAnswer(prompt, setProgress)
        } catch {
          source = headlines ? 'News feed' : 'AI unavailable'
          answer = 'This device could not load the AI model. Check storage and connectivity.\n' + headlines
        }
        setMessages(previous => [...previous, {
          role: 'ATLAS', text: answer, source,
          sources: recent.map(item => item.source_urls?.[0]?.url ?? '').filter(url => url.startsWith('https://')),
        }])
        return
      }
      const result = await execute(text, { evidenceRequest })
      const source = result.providerBacked ? 'Model response' : 'Local analysis'
      setMessages(previous => [...previous, { role: 'ATLAS', text: result.response, source }])
      intelligenceBus.emit('ATLAS_RESPONSE', { query: text, response: result.response })
    } catch {
      setMessages(previous => [...previous, { role: 'ATLAS', text: 'Could not complete this request. Please try again.' }])
    } finally {
      busy.current = false
      setPending(false)
      setProgress('')
    }
  }, [execute])

  useEffect(() => intelligenceBus.subscribe(event => {
    if (event.type === 'EVIDENCE_ASK' && typeof event.payload?.query === 'string') {
      void submit(event.payload.query, true)
    }
  }), [submit])

  return (
    <AssistantStateContext.Provider value={{ overlayOpen, setOverlayOpen, messages, pending, progress, submit, clear: () => setMessages([]) }}>
      {children}
    </AssistantStateContext.Provider>
  )
}

export function useAssistantState() {
  const value = useContext(AssistantStateContext)
  if (!value) throw new Error('AssistantStateProvider is required')
  return value
}
