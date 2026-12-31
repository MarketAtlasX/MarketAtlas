import { createContext, useCallback, useContext, useEffect, useRef, useState, type ReactNode } from 'react'
import { useAtlasAgent } from '../agent/useAtlasAgent'
import { intelligenceBus } from '../../services/intelligenceBus'

interface Message {
  role: 'You' | 'ATLAS'
  text: string
  source?: string
}

interface AssistantContextValue {
  overlayOpen: boolean
  setOverlayOpen: (open: boolean) => void
  messages: Message[]
  pending: boolean
  submit: (query: string, evidenceRequest?: boolean) => void
  clear: () => void
}

const AssistantStateContext = createContext<AssistantContextValue | null>(null)

export function AssistantStateProvider({ children }: { children: ReactNode }) {
  const [overlayOpen, setOverlayOpen] = useState(false)
  const [messages, setMessages] = useState<Message[]>([])
  const [pending, setPending] = useState(false)
  const busy = useRef(false)
  const { execute } = useAtlasAgent()

  const submit = useCallback(async (query: string, evidenceRequest = false) => {
    const text = query.trim()
    if (!text || busy.current) return
    busy.current = true
    setPending(true)
    setMessages(previous => [...previous.slice(-18), { role: 'You', text }])
    try {
      const result = await execute(text, { evidenceRequest })
      const source = result.providerBacked ? 'Model response' : 'Local analysis'
      setMessages(previous => [...previous, { role: 'ATLAS', text: result.response, source }])
      intelligenceBus.emit('ATLAS_RESPONSE', { query: text, response: result.response })
    } catch {
      setMessages(previous => [...previous, { role: 'ATLAS', text: 'Could not complete this request. Please try again.' }])
    } finally {
      busy.current = false
      setPending(false)
    }
  }, [execute])

  useEffect(() => intelligenceBus.subscribe(event => {
    if (event.type === 'EVIDENCE_ASK' && typeof event.payload?.query === 'string') {
      void submit(event.payload.query, true)
    }
  }), [submit])

  return (
    <AssistantStateContext.Provider value={{ overlayOpen, setOverlayOpen, messages, pending, submit, clear: () => setMessages([]) }}>
      {children}
    </AssistantStateContext.Provider>
  )
}

export function useAssistantState() {
  const value = useContext(AssistantStateContext)
  if (!value) throw new Error('AssistantStateProvider is required')
  return value
}
