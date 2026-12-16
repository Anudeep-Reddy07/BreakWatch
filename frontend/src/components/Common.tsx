import { useEffect, useRef, type ReactNode } from 'react'
import { X } from 'lucide-react'
import type { Match } from '../api/client'

export function Badge({ status }: { status: Match['health_status'] }) {
  return <span className={'badge ' + status}><i />{status}</span>
}

export function timestamp(value: string | null) {
  if (!value) return 'Never'
  const date = new Date(value)
  const minutes = Math.floor((Date.now() - date.getTime()) / 60000)
  if (minutes < 1) return 'Just now'
  if (minutes < 60) return minutes + 'm ago'
  if (minutes < 1440) return Math.floor(minutes / 60) + 'h ago'
  return date.toLocaleDateString(undefined, { month: 'short', day: 'numeric', year: 'numeric' })
}

export function Dialog({ title, close, children, drawer = false }: {
  title: string
  close: () => void
  children: ReactNode
  drawer?: boolean
}) {
  const ref = useRef<HTMLDialogElement>(null)
  useEffect(() => {
    const dialog = ref.current!
    dialog.showModal()
    return () => dialog.close()
  }, [])
  return <dialog ref={ref} aria-label={title} className={drawer ? 'drawer' : ''}
    onCancel={close} onClick={event => { if (event.target === ref.current) close() }}>
    <div className="min-h-full">
      <div className="flex items-center justify-between border-b px-6 py-4">
        <h2>{title}</h2>
        <button className="icon" onClick={close} aria-label="Close"><X /></button>
      </div>
      <div className="p-6">{children}</div>
    </div>
  </dialog>
}
