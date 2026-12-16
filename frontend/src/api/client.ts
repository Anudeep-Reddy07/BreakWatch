export type Health = 'healthy' | 'degraded' | 'breaking'

export interface Package {
  id: number
  name: string
  repo_owner: string
  repo_name: string
  health_status: Health
  canary_url: string | null
  last_checked_at: string | null
}

export interface Summary extends Package {
  latency_ms: number | null
  signal_count: number
}

export interface Advisory {
  id: number
  severity: string
  title: string
  root_cause: string
  before_code: string | null
  after_code: string | null
  alternatives: string[]
  source_urls: string[]
  detected_at: string
}

export interface Signal {
  id: number
  source_type: 'issue' | 'release' | 'canary'
  title: string
  body: string | null
  url: string
  created_at: string
}

export interface Detail extends Package {
  signals: Signal[]
  advisories: Advisory[]
}

export interface Match {
  name: string
  health_status: Health | 'untracked'
}

async function request<T>(path: string, body?: object): Promise<T> {
  const response = await fetch('/api/' + path, body && {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  })
  const data = await response.json().catch(() => null)
  if (!response.ok || data === null) {
    const message = Array.isArray(data?.detail) ? data.detail[0]?.msg : data?.detail
    throw new Error(message || 'Cannot reach BreakWatch. Check the API connection.')
  }
  return data
}

export const api = {
  list: () => request<Summary[]>('packages'),
  detail: (id: number) => request<Detail>(`packages/${id}`),
  add: (repo: string, url: string) => request<Package>('packages', { repo, canary_url: url || null }),
  scan: (content: string) => request<Match[]>('manifests/scan', { content }),
  async refresh(id: number) {
    const { task_id } = await request<{ task_id: string }>(`packages/${id}/sync`, {})
    for (let attempt = 0; attempt < 30; attempt++) {
      await new Promise(resolve => setTimeout(resolve, 2000))
      const { status } = await request<{ status: string }>(`packages/sync/${task_id}`)
      if (status === 'SUCCESS') return
      if (status === 'FAILURE' || status === 'REVOKED') throw new Error('Sync failed. Try again later.')
    }
    throw new Error('Sync is still pending. The watchlist will update automatically.')
  },
}
