import { useEffect, useState } from 'react'
import { Activity, ArrowUpRight, CircleDot, Copy, Tag } from 'lucide-react'
import { api, type Detail, type Signal } from '../api/client'
import { Badge, Dialog, timestamp } from './Common'

function CodeBlock({ code, after = false }: { code: string, after?: boolean }) {
  const [label, setLabel] = useState('Copy')
  async function copy() {
    try {
      await navigator.clipboard.writeText(code)
      setLabel('Copied')
    } catch {
      setLabel('Copy failed')
    }
    setTimeout(() => setLabel('Copy'), 2000)
  }
  return <div className={'diff ' + (after ? 'after' : 'before')}>
    <div className="flex justify-between items-center px-4 py-1">
      {after ? '+ After' : '− Before'}
      <button onClick={copy}><Copy />{label}</button>
    </div>
    <pre><code>{code.split(/("[^"\n]*"|'[^'\n]*'|\b(?:from|import|async|await|def|return|class|as|const|let|new)\b)/g)
      .map((token, i) => i % 2 ? <span key={i} className={/^['"]/.test(token) ? 'text-amber-200' : 'text-violet-300'}>{token}</span> : token)}</code></pre>
  </div>
}

function SignalItem({ signal }: { signal: Signal }) {
  const Icon = { issue: CircleDot, release: Tag, canary: Activity }[signal.source_type]
  const latency = signal.source_type === 'canary' && signal.body ? JSON.parse(signal.body).latency_ms : null
  return <li className="flex gap-3 py-4 border-t items-start">
    <Icon className="mt-1 muted" />
    <div className="min-w-0 flex-1">
      <a href={signal.url} target="_blank" rel="noreferrer">{signal.title}
        {latency != null && ' · ' + latency + ' ms'} <ArrowUpRight className="inline" /></a>
      <p className="capitalize">{signal.source_type}</p>
    </div>
    <time title={signal.created_at}>{timestamp(signal.created_at)}</time>
  </li>
}

export default function PackageDetail({ id, close }: { id: number, close: () => void }) {
  const [detail, setDetail] = useState<Detail>()
  const [error, setError] = useState('')
  const [feed, setFeed] = useState('all')
  useEffect(() => {
    async function load() {
      try {
        setDetail(await api.detail(id))
        setError('')
      } catch (err) {
        setError((err as Error).message)
      }
    }
    load()
    const timer = setInterval(load, 60000)
    return () => clearInterval(timer)
  }, [id])
  const items = detail?.signals.filter(s => feed === 'all' || s.source_type === feed)
  return <Dialog title={detail?.name ?? 'Package details'} close={close} drawer>
    {error && <div role="alert">{error}</div>}
    {!detail && !error && <p className="animate-pulse">Loading signals…</p>}
    {detail && <>
      <div className="flex justify-between gap-2 items-center mb-6">
        <p>{detail.repo_owner}/{detail.repo_name}</p><Badge status={detail.health_status} />
      </div>
      <h3>Incident advisories</h3>
      {!detail.advisories.length && <p className="mt-2">No advisories for this package.</p>}
      {detail.advisories.map(a => <article className="advisory" key={a.id}>
        <div className="flex justify-between items-center">
          <strong className="capitalize">{a.severity}</strong><time>{timestamp(a.detected_at)}</time>
        </div>
        <h2>{a.title}</h2><p>{a.root_cause}</p>
        {a.before_code && <CodeBlock code={a.before_code} />}
        {a.after_code && <CodeBlock code={a.after_code} after />}
        {!!a.alternatives.length && <div className="flex flex-wrap items-center gap-2 mt-4">
          Alternatives {a.alternatives.map(name => <code key={name}>{name}</code>)}
        </div>}
        {a.source_urls.map((url, i) => <a className="inline-block mt-3 mr-3" key={url} href={url} target="_blank" rel="noreferrer">
          Source {i + 1} <ArrowUpRight className="inline" /></a>)}
      </article>)}
      <div className="flex justify-between items-center mt-8 mb-3">
        <h3>Recent signals</h3>
        <select aria-label="Signal type" value={feed} onChange={e => setFeed(e.target.value)}>
          <option value="all">All signals</option><option value="issue">Issues</option>
          <option value="release">Releases</option><option value="canary">Canary history</option>
        </select>
      </div>
      <ul>{items?.map(signal => <SignalItem key={signal.id} signal={signal} />)}</ul>
      {!items?.length && <p>No matching signals yet.</p>}
    </>}
  </Dialog>
}
