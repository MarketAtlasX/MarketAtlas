import { useEffect, useRef } from 'react'
import { Maximize2, X } from 'lucide-react'
import { Link, useLocation } from 'react-router-dom'
import AtlasConsole from '../../features/world-command/tabs/AtlasConsole'
import { useAssistantState } from '../state/AssistantStateContext'

export function AtlasOverlay() {
  const { overlayOpen, setOverlayOpen } = useAssistantState()
  const dialog = useRef<HTMLDialogElement>(null)
  const location = useLocation()

  useEffect(() => setOverlayOpen(false), [location, setOverlayOpen])
  useEffect(() => {
    if (overlayOpen) {
      dialog.current?.showModal()
      dialog.current?.querySelector('input')?.focus()
    } else dialog.current?.close()
  }, [overlayOpen])

  if (!overlayOpen) return null
  return (
    <dialog ref={dialog} aria-label="Ask ATLAS" onCancel={() => setOverlayOpen(false)}
      onClick={event => { if (event.target === dialog.current) setOverlayOpen(false) }}
      className="m-auto w-[min(92vw,660px)] rounded-xl bg-[var(--bg-panel)] text-[var(--text-hi)] shadow-2xl backdrop:bg-black/65">
      <div className="flex h-[min(80dvh,540px)] flex-col p-4">
        <div className="mb-3 flex items-center justify-end gap-4 text-xs text-[var(--text-mid)]">
          <Link to="/atlas" className="flex items-center gap-2 hover:text-white"><Maximize2 size={13} /> Full workspace</Link>
          <button aria-label="Close ATLAS" onClick={() => setOverlayOpen(false)}><X size={18} /></button>
        </div>
        <div className="min-h-0 flex-1"><AtlasConsole /></div>
      </div>
    </dialog>
  )
}
