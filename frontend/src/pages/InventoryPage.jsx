import { useEffect, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { AlertTriangle, ArrowDown, ArrowUp, Loader2, Search, ShieldAlert } from 'lucide-react'
import { SeverityBadge } from '../components/Badges'
import DependencyDrawer from '../components/DependencyDrawer'
import Pagination from '../components/Pagination'
import { useDebounce } from '../hooks/useDebounce'
import { errorMessage, getDependencies, getScan, getSummary } from '../services/api'
import { rememberScan } from '../utils/scan'

const PAGE_SIZE = 25
const tag = 'inline-block rounded border px-2 py-0.5 text-xs font-medium'

function VulnCell({ status }) {
  if (status === 'vulnerable') {
    return <span className="inline-flex items-center gap-1 font-semibold"><ShieldAlert size={14} /> Vulnerable</span>
  }
  if (status === 'none_known') return <span className="text-muted">No known advisories</span>
  if (status === 'check_failed') {
    return <span className="inline-flex items-center gap-1"><AlertTriangle size={14} /> Check failed</span>
  }
  return <span className="text-muted">Not checked</span>
}

export default function InventoryPage() {
  const { id } = useParams()
  const [scan, setScan] = useState(null)
  const [summary, setSummary] = useState(null)
  const [q, setQ] = useState('')
  const [direct, setDirect] = useState('')
  const [scope, setScope] = useState('')
  const [vulnerable, setVulnerable] = useState('')
  const [sort, setSort] = useState('name')
  const [order, setOrder] = useState('asc')
  const [page, setPage] = useState(1)
  const [data, setData] = useState({ items: [], total: 0 })
  const [loadedKey, setLoadedKey] = useState(null)
  const [error, setError] = useState('')
  const [selected, setSelected] = useState(null)
  const debouncedQ = useDebounce(q, 300)

  useEffect(() => {
    rememberScan(id)
    getScan(id).then(setScan).catch((err) => setError(errorMessage(err)))
    getSummary(id).then(setSummary).catch(() => {})
  }, [id])

  // The query this page currently WANTS. Data is "loading" until a response for it arrives.
  const queryKey = JSON.stringify([id, debouncedQ.trim(), direct, scope, vulnerable, sort, order, page])
  const loading = loadedKey !== queryKey

  useEffect(() => {
    let cancelled = false
    const params = { page, page_size: PAGE_SIZE, sort, order }
    if (debouncedQ.trim()) params.q = debouncedQ.trim()
    if (direct !== '') params.direct = direct
    if (scope) params.scope = scope
    if (vulnerable !== '') params.vulnerable = vulnerable
    getDependencies(id, params)
      .then((res) => { if (!cancelled) { setData(res); setError('') } })
      .catch((err) => { if (!cancelled) setError(errorMessage(err)) })
      .finally(() => { if (!cancelled) setLoadedKey(queryKey) })
    return () => { cancelled = true }
  }, [id, debouncedQ, direct, scope, vulnerable, sort, order, page, queryKey])

  const change = (setter) => (e) => { setter(e.target.value); setPage(1) }
  const clearFilters = () => { setQ(''); setDirect(''); setScope(''); setVulnerable(''); setPage(1) }
  const filtered = q || direct !== '' || scope || vulnerable !== ''

  return (
    <div className="space-y-5">
      <div>
        <h1 className="text-2xl font-bold tracking-tight">Dependency inventory</h1>
        <p className="mt-1 text-sm text-muted">
          {scan ? <>{scan.owner}/{scan.name} · branch {scan.branch} · </> : null}
          <Link to={`/scans/${id}`} className="underline">scan details</Link> ·{' '}
          <Link to={`/scans/${id}/dashboard`} className="underline">dashboard</Link>
        </p>
      </div>

      {summary && (
        <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
          {[
            ['Total', summary.total_dependencies],
            ['Direct', summary.direct],
            ['Transitive', summary.transitive],
            ['Development', summary.development],
          ].map(([label, value]) => (
            <div key={label} className="card py-3">
              <div className="text-xs uppercase tracking-wide text-muted">{label}</div>
              <div className="text-2xl font-bold">{value}</div>
            </div>
          ))}
        </div>
      )}

      {summary && summary.resolved_versions === false && (
        <div className="flex items-start gap-2 rounded-md border border-ink p-3 text-sm">
          <AlertTriangle size={16} className="mt-0.5 shrink-0" />
          No lockfile was found. Resolved versions are unknown, so vulnerabilities could not be matched.
        </div>
      )}

      <div className="card space-y-3">
        <div className="grid gap-3 md:grid-cols-3 lg:grid-cols-6">
          <div className="relative md:col-span-3 lg:col-span-2">
            <Search size={16} className="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 text-muted" />
            <input
              className="input pl-9"
              placeholder="Search packages..."
              value={q}
              onChange={change(setQ)}
              aria-label="Search packages"
            />
          </div>
          <select className="input" value={direct} onChange={change(setDirect)} aria-label="Filter by direct or transitive">
            <option value="">Direct and transitive</option>
            <option value="true">Direct only</option>
            <option value="false">Transitive only</option>
          </select>
          <select className="input" value={scope} onChange={change(setScope)} aria-label="Filter by scope">
            <option value="">Production and dev</option>
            <option value="production">Production</option>
            <option value="development">Development</option>
          </select>
          <select className="input" value={vulnerable} onChange={change(setVulnerable)} aria-label="Filter by vulnerability">
            <option value="">All packages</option>
            <option value="true">With known vulnerabilities</option>
            <option value="false">Without recorded vulnerabilities</option>
          </select>
          <div className="flex gap-2">
            <select className="input" value={sort} onChange={change(setSort)} aria-label="Sort by">
              <option value="name">Sort: name</option>
              <option value="version">Sort: version</option>
              <option value="scope">Sort: scope</option>
              <option value="direct">Sort: direct</option>
            </select>
            <button
              className="btn-secondary"
              onClick={() => { setOrder(order === 'asc' ? 'desc' : 'asc'); setPage(1) }}
              aria-label={`Order: ${order === 'asc' ? 'ascending' : 'descending'}`}
            >
              {order === 'asc' ? <ArrowUp size={16} /> : <ArrowDown size={16} />}
            </button>
          </div>
        </div>
        {filtered && (
          <button className="text-sm underline" onClick={clearFilters}>Clear filters</button>
        )}
      </div>

      {error && (
        <div role="alert" className="flex items-start gap-2 rounded-md border border-ink p-3 text-sm">
          <AlertTriangle size={16} className="mt-0.5 shrink-0" /> {error}
        </div>
      )}

      <div className="card overflow-x-auto p-0">
        <table className="w-full min-w-[900px] text-left text-sm">
          <thead className="border-b border-line text-xs uppercase tracking-wide text-muted">
            <tr>
              <th className="px-4 py-3">Package</th>
              <th className="px-4 py-3">Resolved</th>
              <th className="px-4 py-3">Requested</th>
              <th className="px-4 py-3">Type</th>
              <th className="px-4 py-3">Scope</th>
              <th className="px-4 py-3">Vulnerabilities</th>
              <th className="px-4 py-3">Highest finding</th>
            </tr>
          </thead>
          <tbody>
            {loading && (
              <tr><td colSpan={7} className="px-4 py-6 text-muted">
                <span className="flex items-center gap-2"><Loader2 size={16} className="animate-spin" /> Loading...</span>
              </td></tr>
            )}
            {!loading && data.items.length === 0 && (
              <tr><td colSpan={7} className="px-4 py-8 text-center text-muted">
                {filtered ? 'No packages match these filters.' : 'No dependencies were extracted for this scan.'}
              </td></tr>
            )}
            {!loading && data.items.map((d) => (
              <tr
                key={d.id}
                onClick={() => setSelected(d.id)}
                className="cursor-pointer border-b border-line last:border-b-0 hover:bg-page"
              >
                <td className="px-4 py-3 font-medium">
                  <button className="text-left underline-offset-2 hover:underline" onClick={(e) => { e.stopPropagation(); setSelected(d.id) }}>
                    {d.name}
                  </button>
                </td>
                <td className="px-4 py-3 font-mono">{d.resolved_version || <span className="text-muted">unresolved</span>}</td>
                <td className="px-4 py-3 font-mono text-muted">{d.requested_version || '-'}</td>
                <td className="px-4 py-3">
                  <span className={`${tag} ${d.is_direct ? 'border-ink bg-ink text-page' : 'border-gray-500'}`}>
                    {d.is_direct ? 'Direct' : 'Transitive'}
                  </span>
                </td>
                <td className="px-4 py-3">
                  <span className={`${tag} border-line ${d.scope === 'development' ? 'border-dashed' : ''}`}>{d.scope}</span>
                </td>
                <td className="px-4 py-3"><VulnCell status={d.vulnerability_status} /></td>
                <td className="px-4 py-3">
                  {d.risk_level ? <SeverityBadge severity={d.risk_level} /> : <span className="text-muted">-</span>}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      <Pagination page={page} pageSize={PAGE_SIZE} total={data.total} onChange={setPage} />

      {selected && (
        <DependencyDrawer scanId={id} packageId={selected} onClose={() => setSelected(null)} onOpen={setSelected} />
      )}
    </div>
  )
}
