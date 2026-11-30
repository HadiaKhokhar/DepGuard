import { useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { AlertTriangle, Download, FileJson, FileText, Loader2 } from 'lucide-react'
import { useRemote } from '../hooks/useRemote'
import { downloadReport, errorMessage, getDashboard, getScan } from '../services/api'
import { formatDate } from '../utils/scan'

const CONTENTS = [
  'Repository information and scanned branch',
  'Scan timestamp and scan configuration',
  'Scan coverage: files analyzed, checks run, checks skipped or failed',
  'Unsupported file information',
  'Dependency summary (direct, transitive, production, development)',
  'Vulnerability findings with evidence, confidence and the path from the root',
  'Supply-chain warnings, labelled confirmed, heuristic or missing evidence',
  'Risk assessment with the scoring formula',
  'Dependency graph summary (V, E, depth, cycles)',
  'Remediation recommendations in priority order',
  'Limitations of the analysis',
]

export default function ReportsPage() {
  const { id } = useParams()
  const scan = useRemote(`rscan|${id}`, () => getScan(id))
  const dash = useRemote(`rdash|${id}`, () => getDashboard(id))
  const [busy, setBusy] = useState('')
  const [error, setError] = useState('')

  async function download(format) {
    setBusy(format)
    setError('')
    try {
      await downloadReport(id, format)
    } catch (err) {
      setError(err.userMessage || errorMessage(err))
    } finally {
      setBusy('')
    }
  }

  if (scan.loading) {
    return <div className="flex items-center gap-2 text-sm text-muted"><Loader2 size={16} className="animate-spin" /> Loading...</div>
  }
  if (scan.error) {
    return (
      <div role="alert" className="flex items-start gap-2 rounded-md border border-ink p-3 text-sm">
        <AlertTriangle size={16} className="mt-0.5 shrink-0" /> {scan.error}
      </div>
    )
  }

  const s = scan.data
  const ready = s.status === 'completed'
  const totals = dash.data?.totals

  return (
    <div className="mx-auto max-w-3xl space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight">Reports</h1>
        <p className="mt-1 text-sm text-muted">
          {s.owner}/{s.name} · branch {s.branch} · scan #{s.id} · {formatDate(s.created_at)}{' '}
          · <Link to={`/scans/${id}`} className="underline">scan details</Link>
        </p>
      </div>

      {!ready && (
        <div className="flex items-start gap-2 rounded-md border border-ink p-3 text-sm">
          <AlertTriangle size={16} className="mt-0.5 shrink-0" />
          Reports are available once the scan has completed. This scan is {s.status.replaceAll('_', ' ')}.
        </div>
      )}

      {totals && (
        <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
          {[
            ['Risk score', dash.data.risk_score ?? '-'],
            ['Dependencies', totals.dependencies],
            ['Findings', totals.findings],
            ['Vulnerable packages', totals.vulnerable_packages],
          ].map(([k, v]) => (
            <div key={k} className="card py-3">
              <div className="text-xs uppercase tracking-wide text-muted">{k}</div>
              <div className="text-2xl font-bold">{v}</div>
            </div>
          ))}
        </div>
      )}

      <section className="card space-y-4">
        <h2 className="text-lg font-semibold">Download</h2>
        <div className="flex flex-wrap gap-3">
          <button className="btn-primary" disabled={!ready || busy !== ''} onClick={() => download('pdf')}>
            {busy === 'pdf' ? <Loader2 size={16} className="animate-spin" /> : <FileText size={16} />}
            PDF report
          </button>
          <button className="btn-secondary" disabled={!ready || busy !== ''} onClick={() => download('json')}>
            {busy === 'json' ? <Loader2 size={16} className="animate-spin" /> : <FileJson size={16} />}
            JSON report
          </button>
        </div>
        {error && (
          <div role="alert" className="flex items-start gap-2 rounded-md border border-ink p-3 text-sm">
            <AlertTriangle size={16} className="mt-0.5 shrink-0" /> {error}
          </div>
        )}
        <p className="text-xs text-muted">
          The PDF shows the most urgent 150 rows per table. The JSON report contains every finding.
          Reports are generated from the stored scan results; nothing is re-scanned.
        </p>
      </section>

      <section className="card space-y-2">
        <h2 className="flex items-center gap-2 text-lg font-semibold"><Download size={18} /> What a report contains</h2>
        <ol className="list-decimal space-y-1 pl-5 text-sm">
          {CONTENTS.map((c) => <li key={c}>{c}</li>)}
        </ol>
        <p className="text-xs text-muted">
          Reports state their limits: DepGuard does not detect every attack and cannot guarantee a project is secure.
        </p>
      </section>
    </div>
  )
}
