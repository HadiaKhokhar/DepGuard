import { useState } from 'react'
import { Link, useParams, useSearchParams } from 'react-router-dom'
import { AlertTriangle, ChevronDown, ChevronUp, Loader2, Search } from 'lucide-react'
import { EvidenceBadge, SeverityBadge } from '../components/Badges'
import Pagination from '../components/Pagination'
import { useDebounce } from '../hooks/useDebounce'
import { useRemote } from '../hooks/useRemote'
import { getFindings } from '../services/api'
import { CATEGORY_LABELS, SEVERITIES, pretty } from '../utils/palette'

const PAGE_SIZE = 20

function Detail({ label, children }) {
  return (
    <div>
      <dt className="text-xs uppercase tracking-wide text-muted">{label}</dt>
      <dd className="mt-0.5 break-all text-sm">{children}</dd>
    </div>
  )
}

function FindingCard({ f }) {
  const [open, setOpen] = useState(false)
  const ev = f.evidence || {}
  const refs = Array.isArray(ev.references) ? ev.references : []
  const breakdown = ev.score_breakdown

  return (
    <article className="card space-y-3">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="min-w-0 space-y-1.5">
          <div className="flex flex-wrap items-center gap-2">
            <SeverityBadge severity={f.severity} />
            <EvidenceBadge type={f.evidence_type} />
            <span className="text-xs uppercase tracking-wide text-muted">{CATEGORY_LABELS[f.category] || pretty(f.category)}</span>
          </div>
          <h3 className="font-semibold">{f.title || pretty(f.subtype)}</h3>
          <div className="font-mono text-sm text-muted">
            {f.package ? `${f.package}@${f.version || '?'}` : 'Whole project'}
            {f.is_direct != null && <> · {f.is_direct ? 'direct' : 'transitive'} · {f.scope}</>}
          </div>
        </div>
        <div className="text-right">
          <div className="text-xs uppercase tracking-wide text-muted">Risk score</div>
          <div className="text-2xl font-bold tabular-nums">{f.risk_score}</div>
        </div>
      </div>

      <p className="text-sm">{f.explanation}</p>

      <div className="border-l-2 border-ink pl-3 text-sm">
        <div className="font-medium">Recommended action</div>
        <p className="text-muted">{f.remediation}</p>
        <p className="mt-1 text-xs text-muted">
          Fix available: {f.fix_available == null ? 'not applicable' : f.fix_available ? 'yes' : 'no'} · Confidence: {f.confidence}
        </p>
      </div>

      <button className="inline-flex items-center gap-1 text-sm underline" onClick={() => setOpen(!open)} aria-expanded={open}>
        {open ? <ChevronUp size={14} /> : <ChevronDown size={14} />}
        {open ? 'Hide evidence' : 'Show evidence'}
      </button>

      {open && (
        <div className="space-y-4 border-t border-line pt-3">
          <dl className="grid gap-3 sm:grid-cols-2">
            {ev.osv_id && <Detail label="Advisory">{ev.osv_id}{ev.cve_id ? ` (${ev.cve_id})` : ''}</Detail>}
            {ev.installed_version && <Detail label="Installed version">{ev.installed_version}</Detail>}
            {ev.fixed_version && <Detail label="Fixed in">{ev.fixed_version}</Detail>}
            {ev.latest_version && <Detail label="Latest version">{ev.latest_version}</Detail>}
            {ev.cvss_score != null && <Detail label="CVSS v3 score">{ev.cvss_score}</Detail>}
            {ev.severity_source && <Detail label="Severity source">{pretty(ev.severity_source)}</Detail>}
            {ev.match_check && <Detail label="Version match">{pretty(ev.match_check)}</Detail>}
            {ev.source && <Detail label="Source URL">{ev.source}</Detail>}
            {ev.license && <Detail label="License">{ev.license}</Detail>}
            {ev.also_known_as?.length > 0 && <Detail label="Also known as">{ev.also_known_as.join(', ')}</Detail>}
          </dl>

          {ev.path?.length > 0 && (
            <div>
              <div className="mb-1 text-sm font-medium">Path from the project root (BFS shortest path)</div>
              <p className="break-all rounded border border-line p-2 font-mono text-xs">
                PROJECT → {ev.path.join(' → ')}
              </p>
            </div>
          )}

          {breakdown && (
            <div>
              <div className="mb-1 text-sm font-medium">How the score was computed</div>
              <p className="font-mono text-xs text-muted">
                {Object.entries(breakdown).map(([k, v]) => `${pretty(k)}: ${v}`).join(' · ')}
              </p>
            </div>
          )}

          {refs.length > 0 && (
            <div>
              <div className="mb-1 text-sm font-medium">References</div>
              <ul className="space-y-1 text-xs">
                {refs.map((u) => (
                  <li key={u} className="break-all">
                    <a href={u} target="_blank" rel="noopener noreferrer" className="underline">{u}</a>
                  </li>
                ))}
              </ul>
            </div>
          )}

          <details>
            <summary className="cursor-pointer text-sm">Raw evidence (JSON)</summary>
            <pre className="mt-2 max-h-64 overflow-auto rounded border border-line p-2 text-xs">{JSON.stringify(ev, null, 2)}</pre>
          </details>
        </div>
      )}
    </article>
  )
}

export default function FindingsPage() {
  const { id } = useParams()
  const [searchParams] = useSearchParams()
  const [severity, setSeverity] = useState(searchParams.get('severity') || '')
  const [category, setCategory] = useState('')
  const [evidence, setEvidence] = useState('')
  const [direct, setDirect] = useState('')
  const [scope, setScope] = useState('')
  const [q, setQ] = useState('')
  const [page, setPage] = useState(1)
  const debouncedQ = useDebounce(q, 300)

  const key = JSON.stringify([id, severity, category, evidence, direct, scope, debouncedQ.trim(), page])
  const { loading, data, error } = useRemote(`findings|${key}`, () => {
    const params = { page, page_size: PAGE_SIZE }
    if (severity) params.severity = severity
    if (category) params.category = category
    if (evidence) params.evidence_type = evidence
    if (direct !== '') params.direct = direct
    if (scope) params.scope = scope
    if (debouncedQ.trim()) params.q = debouncedQ.trim()
    return getFindings(id, params)
  })

  const change = (setter) => (e) => { setter(e.target.value); setPage(1) }
  const filtered = severity || category || evidence || direct !== '' || scope || q
  const clear = () => { setSeverity(''); setCategory(''); setEvidence(''); setDirect(''); setScope(''); setQ(''); setPage(1) }

  return (
    <div className="space-y-5">
      <div>
        <h1 className="text-2xl font-bold tracking-tight">Findings</h1>
        <p className="mt-1 text-sm text-muted">
          Ordered most urgent first by DepGuard's own binary min-heap (severity, then risk score).{' '}
          <Link to={`/scans/${id}/dashboard`} className="underline">dashboard</Link>
        </p>
      </div>

      <div className="card space-y-3">
        <div className="grid gap-3 md:grid-cols-4">
          <div className="relative md:col-span-2">
            <Search size={16} className="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 text-muted" />
            <input className="input pl-9" placeholder="Search by package name..." value={q} onChange={change(setQ)} aria-label="Search findings by package" />
          </div>
          <select className="input" value={severity} onChange={change(setSeverity)} aria-label="Severity">
            <option value="">All severities</option>
            {SEVERITIES.map((s) => <option key={s} value={s}>{s}</option>)}
          </select>
          <select className="input" value={category} onChange={change(setCategory)} aria-label="Category">
            <option value="">All categories</option>
            {Object.entries(CATEGORY_LABELS).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
          </select>
          <select className="input" value={evidence} onChange={change(setEvidence)} aria-label="Evidence type">
            <option value="">All evidence types</option>
            <option value="confirmed">Confirmed</option>
            <option value="heuristic">Heuristic</option>
            <option value="missing_evidence">Missing evidence</option>
          </select>
          <select className="input" value={direct} onChange={change(setDirect)} aria-label="Direct or transitive">
            <option value="">Direct and transitive</option>
            <option value="true">Direct only</option>
            <option value="false">Transitive only</option>
          </select>
          <select className="input" value={scope} onChange={change(setScope)} aria-label="Scope">
            <option value="">Production and dev</option>
            <option value="production">Production</option>
            <option value="development">Development</option>
          </select>
        </div>
        {data && (
          <div className="flex flex-wrap gap-2 text-xs">
            {SEVERITIES.map((s) => (
              <span key={s} className="rounded border border-line px-2 py-0.5">{s}: <strong>{data.severity_counts[s]}</strong></span>
            ))}
          </div>
        )}
        {filtered && <button className="text-sm underline" onClick={clear}>Clear filters</button>}
      </div>

      {loading && <div className="flex items-center gap-2 text-sm text-muted"><Loader2 size={16} className="animate-spin" /> Loading findings...</div>}
      {error && (
        <div role="alert" className="flex items-start gap-2 rounded-md border border-ink p-3 text-sm">
          <AlertTriangle size={16} className="mt-0.5 shrink-0" /> {error}
        </div>
      )}
      {data && data.items.length === 0 && (
        <div className="card text-sm text-muted">
          {filtered
            ? 'No findings match these filters.'
            : 'No findings were recorded for this scan. That means none of the checks that ran found an issue, not that the project is secure. See the dashboard for which checks ran.'}
        </div>
      )}
      {data && data.items.map((f) => <FindingCard key={f.id} f={f} />)}
      {data && data.total > 0 && <Pagination page={page} pageSize={PAGE_SIZE} total={data.total} onChange={setPage} />}
    </div>
  )
}
