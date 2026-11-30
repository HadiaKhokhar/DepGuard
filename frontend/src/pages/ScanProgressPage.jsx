import { useEffect, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { AlertTriangle, CheckCircle2, Circle, Loader2, XCircle } from 'lucide-react'
import { errorMessage, getScan, getSummary } from '../services/api'
import { FINISHED, STAGES, formatDate, rememberScan } from '../utils/scan'

function Stage({ label, state }) {
  return (
    <li className="flex items-center gap-3 py-2 text-sm">
      {state === 'done' && <CheckCircle2 size={18} />}
      {state === 'active' && <Loader2 size={18} className="animate-spin" />}
      {state === 'todo' && <Circle size={18} className="text-muted" />}
      <span className={state === 'todo' ? 'text-muted' : state === 'active' ? 'font-semibold' : ''}>{label}</span>
    </li>
  )
}

export default function ScanProgressPage() {
  const { id } = useParams()
  const [scan, setScan] = useState(null)
  const [summary, setSummary] = useState(null)
  const [error, setError] = useState('')

  useEffect(() => {
    rememberScan(id)
    let cancelled = false
    let timer

    async function poll() {
      try {
        const data = await getScan(id)
        if (cancelled) return
        setScan(data)
        setError('')
        if (data.status === 'completed') {
          setSummary(await getSummary(id))
        }
        if (!FINISHED.includes(data.status)) timer = setTimeout(poll, 1500)
      } catch (err) {
        if (cancelled) return
        setError(errorMessage(err))
        if (err?.response?.status !== 404) timer = setTimeout(poll, 4000)
      }
    }
    poll()
    return () => { cancelled = true; clearTimeout(timer) }
  }, [id])

  if (error && !scan) {
    return (
      <div className="mx-auto max-w-2xl">
        <div role="alert" className="card flex items-start gap-3">
          <AlertTriangle size={20} className="mt-0.5 shrink-0" />
          <div>
            <div className="font-semibold">Could not load this scan</div>
            <p className="mt-1 text-sm text-muted">{error}</p>
            <Link to="/" className="btn-secondary mt-3">Back to Home</Link>
          </div>
        </div>
      </div>
    )
  }
  if (!scan) {
    return (
      <div className="flex items-center gap-2 text-sm text-muted">
        <Loader2 size={16} className="animate-spin" /> Loading scan...
      </div>
    )
  }

  const failed = scan.status === 'failed'
  const currentIndex = STAGES.findIndex((s) => s.key === scan.status)
  const coverage = scan.coverage || {}

  return (
    <div className="mx-auto max-w-3xl space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight">{scan.owner}/{scan.name}</h1>
        <p className="mt-1 text-sm text-muted">
          Scan #{scan.id} · branch {scan.branch || '(resolving)'} · {scan.config} · started {formatDate(scan.created_at)}
        </p>
      </div>

      <section className="card">
        <h2 className="mb-2 text-lg font-semibold">Scan stages</h2>
        <ul>
          {STAGES.map((stage, i) => {
            let state = 'todo'
            if (!failed && (scan.status === 'completed' || i < currentIndex)) state = 'done'
            else if (!failed && i === currentIndex) state = 'active'
            return <Stage key={stage.key} label={stage.label} state={state} />
          })}
          {failed && (
            <li className="flex items-center gap-3 py-2 text-sm font-semibold">
              <XCircle size={18} /> Failed
            </li>
          )}
        </ul>
        <p className="mt-2 text-xs text-muted">
          Stages are reported by the backend as they happen. Graph, vulnerability and risk stages
          are added in later phases.
        </p>
      </section>

      {failed && (
        <div role="alert" className="card flex items-start gap-3">
          <AlertTriangle size={20} className="mt-0.5 shrink-0" />
          <div>
            <div className="font-semibold">The scan did not complete</div>
            <p className="mt-1 text-sm">{scan.error_message || 'Unknown error.'}</p>
            <Link to="/" className="btn-secondary mt-3">Try another repository</Link>
          </div>
        </div>
      )}

      {summary && (
        <section className="card space-y-4">
          <h2 className="text-lg font-semibold">Result</h2>
          <dl className="grid grid-cols-2 gap-4 sm:grid-cols-4">
            {[
              ['Total packages', summary.total_dependencies],
              ['Direct', summary.direct],
              ['Transitive', summary.transitive],
              ['Development', summary.development],
            ].map(([label, value]) => (
              <div key={label}>
                <dt className="text-xs uppercase tracking-wide text-muted">{label}</dt>
                <dd className="text-2xl font-bold">{value}</dd>
              </div>
            ))}
          </dl>

          <div className="text-sm">
            <span className="font-medium">Lockfile used: </span>
            {summary.lockfile || 'none'}
            {summary.resolved_versions === false && (
              <p className="mt-2 flex items-start gap-2 rounded-md border border-ink p-3">
                <AlertTriangle size={16} className="mt-0.5 shrink-0" />
                No lockfile was found, so exact installed versions and transitive dependencies
                cannot be established. Only the declared version ranges are shown.
              </p>
            )}
          </div>

          {summary.warnings.length > 0 && (
            <div>
              <div className="mb-1 text-sm font-medium">Notes about this scan</div>
              <ul className="list-disc space-y-1 pl-5 text-sm text-muted">
                {summary.warnings.map((w, i) => <li key={i}>{w}</li>)}
              </ul>
            </div>
          )}

          {coverage.unsupported_files?.length > 0 && (
            <div className="text-sm">
              <span className="font-medium">Unsupported files found: </span>
              {coverage.unsupported_files.map((u) => `${u.file} (${u.ecosystem})`).join(', ')}
            </div>
          )}

          <div className="flex flex-wrap gap-3">
            <Link to={`/scans/${scan.id}/dashboard`} className="btn-primary">Security dashboard</Link>
            <Link to={`/scans/${scan.id}/findings`} className="btn-secondary">Findings</Link>
            <Link to={`/scans/${scan.id}/inventory`} className="btn-secondary">Dependency inventory</Link>
            <Link to={`/scans/${scan.id}/graph`} className="btn-secondary">Dependency graph</Link>
            <Link to={`/scans/${scan.id}/algorithms`} className="btn-secondary">Algorithm Lab</Link>
            <Link to={`/scans/${scan.id}/reports`} className="btn-secondary">Reports</Link>
          </div>
        </section>
      )}
    </div>
  )
}
