import { useEffect, useState } from 'react'
import { Activity, Box, CheckCircle2, ChevronRight, CircleAlert, FileScan, Layers, Plus, RefreshCw, Search } from 'lucide-react'
import { api, type Summary } from '../api/client'
import { Badge, timestamp } from '../components/Common'
import PackageForm, { type Mode } from '../components/PackageForm'
import PackageDetail from '../components/PackageDetail'

export default function Dashboard() {
  const [rows, setRows] = useState<Summary[]>()
  const [mode, setMode] = useState<Mode>()
  const [selected, setSelected] = useState<number>()
  const [busy, setBusy] = useState<number>()
  const [error, setError] = useState('')
  const [search, setSearch] = useState('')
  const [filter, setFilter] = useState('all')

  async function load(id?: number) {
    setBusy(id)
    setError('')
    try {
      if (id) await api.refresh(id)
      setRows(await api.list())
    } catch (err) {
      setError((err as Error).message)
    } finally {
      setBusy(undefined)
    }
  }

  useEffect(() => { load() }, [])

  useEffect(() => {
    const timer = setInterval(() => { if (!document.hidden && !busy) load() }, 60000)
    return () => clearInterval(timer)
  }, [busy])

  const visible = rows?.filter(row => (filter === 'all' || row.health_status === filter)
    && [row.name, row.repo_owner, row.repo_name].join(' ').includes(search.trim().toLowerCase()))
  const metrics = [
    { label: 'Tracked dependencies', icon: Layers, count: rows?.length, tone: 'violet' },
    { label: 'Breaking alerts', icon: CircleAlert, count: rows?.filter(r => r.health_status === 'breaking').length, tone: 'breaking' },
    { label: 'Healthy packages', icon: CheckCircle2, count: rows?.filter(r => r.health_status === 'healthy').length, tone: 'healthy' },
  ]

  return <>
    <header><nav className="wrap flex items-center gap-5">
      <a href="/" className="brand"><Activity />BreakWatch</a>
      <span className="border-l pl-5 muted">Dashboard</span>
    </nav></header>
    <main className="wrap">
      <div className="flex flex-wrap gap-4 justify-between items-center">
        <h1>Dependency overview</h1>
        <div className="flex gap-2">
          <button onClick={() => setMode('Scan manifest')}><FileScan />Scan manifest</button>
          <button className="primary" onClick={() => setMode('Add package')}><Plus />Add package</button>
        </div>
      </div>
      <section className="metrics" aria-label="Health summary">
        {metrics.map(({ label, icon: Icon, count, tone }) => <article key={label}>
          <div className={'tile ' + tone}><Icon /></div>
          <div><p>{label}</p><strong>{count ?? '—'}</strong></div>
        </article>)}
      </section>
      {error && <div role="alert" className="flex justify-between items-center mb-4">{error}
        <button onClick={() => load()}>Reload</button></div>}
      <section className="panel">
        <div className="flex flex-wrap items-center justify-between gap-3 p-5">
          <h2>Watchlist <small>{visible?.length ?? '—'}</small></h2>
          <div className="flex gap-2 w-full sm:w-auto">
            <div className="search"><Search /><input aria-label="Search packages" placeholder="Search packages…" value={search}
              onChange={e => setSearch(e.target.value)} /></div>
            <select aria-label="Filter by status" value={filter} onChange={e => setFilter(e.target.value)}>
              <option value="all">All statuses</option>
              {['Healthy', 'Degraded', 'Breaking'].map(s => <option key={s} value={s.toLowerCase()}>{s}</option>)}
            </select>
          </div>
        </div>
        <div className="row columns"><span>Dependency</span><span>Status</span><span>Last checked</span><span>Canary latency</span><span>Signals</span></div>
        {visible?.map(row => <div className="row entry" key={row.id}>
          <button className="package" onClick={() => setSelected(row.id)}>
            <Box /><span className="truncate">{row.name}<span className="block muted truncate">{row.repo_owner}/{row.repo_name}</span></span>
          </button>
          <Badge status={row.health_status} />
          <span className="checked" title={row.last_checked_at ?? ''}>{timestamp(row.last_checked_at)}</span>
          <span className="latency" title={row.canary_url ?? 'No canary configured'}>
            {row.latency_ms == null ? '—' : Math.round(row.latency_ms) + ' ms'}
          </span>
          <span className="signals">{row.signal_count}</span>
          <div className="actions">
            <button className="icon" disabled={busy !== undefined} aria-label={'Refresh ' + row.name}
              onClick={() => load(row.id)}><RefreshCw className={busy === row.id ? 'animate-spin' : ''} /></button>
            <ChevronRight />
          </div>
        </div>)}
        {!rows && !error && <div className="p-5 space-y-4 animate-pulse" role="status" aria-label="Loading watchlist">
          {[1,2,3].map(n => <div key={n} className="h-12 bg-slate-100 rounded-lg" />)}
        </div>}
        {visible?.length === 0 && <div className="empty">
          <Box /><h2>{rows?.length ? 'No matching packages' : 'Track your first dependency'}</h2>
          {rows?.length ? <button onClick={() => { setFilter('all'); setSearch('') }}>Clear filters</button> :
            <><p>Add a GitHub repository to monitor releases, issues and availability.</p>
              <button onClick={() => setMode('Add package')}><Plus />Add package</button></>}
        </div>}
      </section>
    </main>
    {mode && <PackageForm mode={mode} close={() => setMode(undefined)} added={() => {
      setMode(undefined); setSearch(''); setFilter('all'); load()
    }} />}
    {selected && <PackageDetail id={selected} close={() => setSelected(undefined)} />}
  </>
}
