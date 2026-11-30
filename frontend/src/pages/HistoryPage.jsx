import { useState } from 'react'
import { Link } from 'react-router-dom'
import { AlertTriangle, FileText, Loader2, RefreshCw, Trash2 } from 'lucide-react'
import ConfirmDialog from '../components/ConfirmDialog'
import Pagination from '../components/Pagination'
import { useRemote } from '../hooks/useRemote'
import { deleteScan, errorMessage, getHistory } from '../services/api'
import { pretty } from '../utils/palette'
import { STAGES, formatDate } from '../utils/scan'

const PAGE_SIZE = 15
const ACTIVE = STAGES.map((s) => s.key).filter((k) => k !== 'completed')

export default function HistoryPage() {
  const [status, setStatus] = useState('')
  const [page, setPage] = useState(1)
  const [refresh, setRefresh] = useState(0)
  const [target, setTarget] = useState(null)
  const [busy, setBusy] = useState(false)
  const [actionError, setActionError] = useState('')

  const { loading, data, error } = useRemote(`history|${status}|${page}|${refresh}`, () =>
    getHistory({ limit: PAGE_SIZE, offset: (page - 1) * PAGE_SIZE, ...(status ? { status } : {}) }),
  )

  async function confirmDelete() {
    setBusy(true)
    setActionError('')
    try {
      await deleteScan(target.id)
      if (data.items.length === 1 && page > 1) setPage(page - 1)
      setRefresh((r) => r + 1)
    } catch (err) {
      setActionError(errorMessage(err))
    } finally {
      setBusy(false)
      setTarget(null)
    }
  }

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">Scan history</h1>
          <p className="mt-1 text-sm text-muted">Every scan is stored. Open one to review its results or download its report.</p>
        </div>
        <div className="flex gap-2">
          <select
            className="input w-auto"
            value={status}
            onChange={(e) => { setStatus(e.target.value); setPage(1) }}
            aria-label="Filter by status"
          >
            <option value="">All scans</option>
            <option value="completed">Completed</option>
            <option value="failed">Failed</option>
            <option value="active">Running</option>
          </select>
          <button className="btn-secondary" onClick={() => setRefresh((r) => r + 1)} aria-label="Refresh">
            <RefreshCw size={16} />
          </button>
        </div>
      </div>

      {(error || actionError) && (
        <div role="alert" className="flex items-start gap-2 rounded-md border border-ink p-3 text-sm">
          <AlertTriangle size={16} className="mt-0.5 shrink-0" /> {error || actionError}
        </div>
      )}

      <div className="card overflow-x-auto p-0">
        <table className="w-full min-w-[900px] text-left text-sm">
          <thead className="border-b border-line text-xs uppercase tracking-wide text-muted">
            <tr>
              <th className="px-4 py-3">Repository</th>
              <th className="px-4 py-3">Branch</th>
              <th className="px-4 py-3">Scanned</th>
              <th className="px-4 py-3">Status</th>
              <th className="px-4 py-3">Deps</th>
              <th className="px-4 py-3">Vulns</th>
              <th className="px-4 py-3">Risk</th>
              <th className="px-4 py-3 text-right">Actions</th>
            </tr>
          </thead>
          <tbody>
            {loading && (
              <tr><td colSpan={8} className="px-4 py-6 text-muted">
                <span className="flex items-center gap-2"><Loader2 size={16} className="animate-spin" /> Loading...</span>
              </td></tr>
            )}
            {data && data.items.length === 0 && (
              <tr><td colSpan={8} className="px-4 py-8 text-center text-muted">
                {status ? 'No scans match this filter.' : 'No scans yet. Submit a repository on the Home page.'}
              </td></tr>
            )}
            {data && data.items.map((s) => {
              const active = ACTIVE.includes(s.status)
              const done = s.status === 'completed'
              return (
                <tr key={s.id} className="border-b border-line align-top last:border-b-0">
                  <td className="px-4 py-3">
                    <Link to={done ? `/scans/${s.id}/dashboard` : `/scans/${s.id}`} className="font-medium underline-offset-2 hover:underline">
                      {s.owner}/{s.name}
                    </Link>
                    <div className="text-xs text-muted">#{s.id} · {s.config}</div>
                    {s.status === 'failed' && s.error_message && (
                      <div className="mt-1 max-w-xs text-xs text-muted">{s.error_message}</div>
                    )}
                  </td>
                  <td className="px-4 py-3 font-mono text-xs">{s.branch || '-'}</td>
                  <td className="px-4 py-3 text-xs">{formatDate(s.created_at)}</td>
                  <td className="px-4 py-3">
                    <span className={`badge ${s.status === 'failed' ? 'border-dashed' : ''} ${done ? 'bg-ink text-page' : ''}`}>
                      {active && <Loader2 size={12} className="mr-1 animate-spin" />}
                      {active ? 'running' : pretty(s.status)}
                    </span>
                  </td>
                  <td className="px-4 py-3 tabular-nums">{s.dependency_count}</td>
                  <td className="px-4 py-3 tabular-nums">{s.vulnerability_count}</td>
                  <td className="px-4 py-3 tabular-nums">{s.risk_score ?? '-'}</td>
                  <td className="px-4 py-3">
                    <div className="flex justify-end gap-2">
                      <Link to={`/scans/${s.id}`} className="btn-secondary px-3 py-1.5">Open</Link>
                      {done && (
                        <Link to={`/scans/${s.id}/reports`} className="btn-secondary px-3 py-1.5" aria-label={`Reports for scan ${s.id}`}>
                          <FileText size={14} />
                        </Link>
                      )}
                      {!active && (
                        <button className="btn-secondary px-3 py-1.5" onClick={() => setTarget(s)} aria-label={`Delete scan ${s.id}`}>
                          <Trash2 size={14} />
                        </button>
                      )}
                    </div>
                  </td>
                </tr>
              )
            })}
          </tbody>
        </table>
      </div>

      {data && data.total > 0 && <Pagination page={page} pageSize={PAGE_SIZE} total={data.total} onChange={setPage} />}

      {target && (
        <ConfirmDialog
          title="Delete this scan?"
          message={`Scan #${target.id} of ${target.owner}/${target.name} and all of its dependencies, findings and reports will be permanently removed.`}
          confirmLabel="Delete scan"
          busy={busy}
          onConfirm={confirmDelete}
          onCancel={() => setTarget(null)}
        />
      )}
    </div>
  )
}
