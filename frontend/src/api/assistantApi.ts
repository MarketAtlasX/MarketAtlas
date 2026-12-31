export interface AssistantCapabilities {
  structured_agent: boolean
}

const UNAVAILABLE: AssistantCapabilities = {
  structured_agent: false,
}

let cached: AssistantCapabilities | null = null
let expiresAt = 0
let pending: Promise<AssistantCapabilities> | null = null

/** Read which provider-backed assistant features the backend can serve. */
export async function getAssistantCapabilities(): Promise<AssistantCapabilities> {
  if (cached && Date.now() < expiresAt) return cached
  if (!pending) {
    pending = fetch('/api/assistant/capabilities', { signal: AbortSignal.timeout(3000) })
      .then(async response => {
        if (!response.ok) return UNAVAILABLE
        const data = (await response.json()) as Partial<AssistantCapabilities>
        return {
          structured_agent: data.structured_agent === true,
        }
      })
      .catch(() => UNAVAILABLE)
      .then(capabilities => {
        expiresAt = Date.now() + (capabilities.structured_agent ? 300000 : 30000)
        cached = capabilities
        return capabilities
      })
      .finally(() => {
        pending = null
      })
  }
  return pending
}
