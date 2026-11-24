import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { Loader2 } from 'lucide-react'
import { errorMessage, listScans } from '../services/api'
import { formatDate } from '../utils/scan'

export default function RecentScans() {
  const [state, setState] = useState({ loading: true, items: [], error: '' })

  useEffect(() => {
    let cancelled = false
    listScans(6)
      .then((data) => !cancelled && setState({ loading: false, items: data.items, error: '' }))
      .catch((err) => !cancelled && setState({ loading: false, items: [], error: errorMessage(err) }))
    return () => { cancelled = true }
  }, [])

  return (
    <section className="card">
      <h2 className="mb-3 text-lg font-semibold">Recent scans</h2>
      {state.loading && (
        <div className="flex items-center gap-2 text-sm text-muted">
          <Loader2 size={16} className="animate-spin" /> Loading...
        </div>
      )}
      {state.error && <p className="text-sm">{state.error}</p>}
      {!state.loading && !state.error && state.items.length === 0 && (
        <p className="text-sm text-muted">No scans yet. Submit a repository above to create the first one.</p>
      )}
      <ul>
        {state.items.map((s) => (
          <li key={s.id} className="border-b border-line last:border-b-0">
            <Link to={`/scans/${s.id}`} className="flex items-center justify-between gap-4 py-3 hover:bg-page">
              <div className="min-w-0">
                <div className="truncate font-medium">{s.owner}/{s.name}</div>
                <div className="text-xs text-muted">
                  {s.branch || 'branch pending'} · {formatDate(s.created_at)}
                </div>
              </div>
              <span className="badge shrink-0">{s.status.replaceAll('_', ' ')}</span>
            </Link>
          </li>
        ))}
      </ul>
    </section>
  )
}
