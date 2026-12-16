import { useState, type FormEvent } from 'react'
import { Github, LoaderCircle, ScanLine } from 'lucide-react'
import { api, type Match } from '../api/client'
import { Badge, Dialog } from './Common'

export type Mode = 'Add package' | 'Scan manifest'

export default function PackageForm({ mode, close, added }: {
  mode: Mode
  close: () => void
  added: () => void
}) {
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [results, setResults] = useState<Match[]>()
  const scan = mode === 'Scan manifest'

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const data = new FormData(event.currentTarget)
    setBusy(true)
    setError('')
    try {
      if (scan) {
        setResults(await api.scan(String(data.get('content'))))
      } else {
        const repo = String(data.get('repo')).trim().replace(/^https?:\/\/github\.com\//i, '').replace(/\/$/, '').replace(/\.git$/, '')
        await api.add(repo, String(data.get('url')).trim())
        added()
      }
    } catch (err) {
      setError((err as Error).message)
    } finally {
      setBusy(false)
    }
  }

  return <Dialog title={mode} close={close}>
    <form onSubmit={submit} className="space-y-5">
      {scan ? <>
        <label>requirements.txt
          <textarea name="content" required disabled={busy} rows={6} spellCheck={false}
            placeholder={'edge-tts==7.0.0\nhttpx>=0.28\nfastapi'} onChange={() => setResults(undefined)} />
        </label>
        {results ? <div aria-live="polite">
          <h3>{results.length ? results.length + ' dependencies found' : 'No package names found'}</h3>
          {results.map(item => <div key={item.name} className="flex justify-between items-center border-b py-2">
            <code>{item.name}</code><Badge status={item.health_status} />
          </div>)}
        </div> : <p>Compare your dependencies with the current watchlist.</p>}
      </> : <>
        <label>GitHub repository
          <input name="repo" required disabled={busy} placeholder="rany2/edge-tts" />
        </label>
        <label>Canary URL <span className="muted font-normal">(optional)</span>
          <input name="url" type="url" disabled={busy} placeholder="https://api.example.com/health" />
        </label>
        <p>BreakWatch will fetch recent issues and releases and check the endpoint if provided.</p>
      </>}
      {error && <div role="alert">{error}</div>}
      <div className="flex justify-end gap-2">
        <button type="button" onClick={close}>Cancel</button>
        <button className="primary" disabled={busy}>
          {busy ? <LoaderCircle className="animate-spin" /> : scan ? <ScanLine /> : <Github />}
          {busy ? 'Checking…' : mode}
        </button>
      </div>
    </form>
  </Dialog>
}
