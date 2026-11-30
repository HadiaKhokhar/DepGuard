import { Link, useParams } from 'react-router-dom'
import { AlertTriangle, Loader2 } from 'lucide-react'
import BarBlock from '../components/BarBlock'
import { SeverityBadge } from '../components/Badges'
import { useRemote } from '../hooks/useRemote'
import { getDashboard } from '../services/api'
import { pretty } from '../utils/palette'

function Stat({ label, value, to }) {
  const body = (
    <>
      <div className="text-xs uppercase tracking-wide text-muted">{label}</div>
      <div className="text-2xl font-bold">{value}</div>
    </>
  )
  return to
    ? <Link to={to} className="card block py-3 hover:bg-page">{body}</Link>
    : <div className="card py-3">{body}</div>
}

function Row({ label, children }) {
  return (
    <div className="flex justify-between gap-4 border-b border-line py-1.5 text-sm last:border-b-0">
      <span className="text-muted">{label}</span>
      <span className="text-right font-medium">{children}</span>
    </div>
  )
}

function Coverage({ sec }) {
  if (!sec) return <p className="text-sm text-muted">Security analysis has not run for this scan.</p>
  const reg = sec.registry
  return (
    <div className="grid gap-6 md:grid-cols-2">
      <div>
        <Row label="Scan configuration">{sec.config}</Row>
        <Row label="Vulnerability check (OSV.dev)">{pretty(sec.vulnerability_check || 'not run')}</Row>
        <Row label="Packages checked">{sec.vulnerability_checked_packages ?? 0}</Row>
        <Row label="Skipped (no resolved version)">{sec.vulnerability_skipped_unresolved ?? 0}</Row>
        <Row label="OSV lookups that failed">{sec.osv_failed_packages ?? 0}</Row>
        <Row label="Advisory details unavailable">{sec.advisory_detail_failures ?? 0}</Row>
        <Row label="Matches dropped by local version check">{sec.dropped_by_local_verification ?? 0}</Row>
      </div>
      <div>
        {reg && (
          <>
            <Row label="Registry lookups (limit)">{reg.limit}</Row>
            <Row label="Registry checked">{reg.checked}</Row>
            <Row label="Registry failed">{reg.failed}</Row>
            <Row label="Package not found in registry">{reg.not_found}</Row>
            <Row label="Skipped (non-npm source)">{reg.skipped_non_npm_source}</Row>
            <Row label="Not attempted (over limit)">{reg.not_attempted_over_limit}</Row>
          </>
        )}
        <div className="pt-2 text-sm">
          <div className="font-medium">Checks run</div>
          <p className="text-muted">{sec.checks_run.length ? sec.checks_run.join(', ') : 'none'}</p>
          {sec.checks_skipped.length > 0 && (
            <>
              <div className="mt-2 font-medium">Checks skipped</div>
              <ul className="list-disc pl-5 text-muted">
                {sec.checks_skipped.map((s) => <li key={s}>{s}</li>)}
              </ul>
            </>
          )}
        </div>
      </div>
    </div>
  )
}

export default function DashboardPage() {
  const { id } = useParams()
  const { loading, data, error } = useRemote(`dash|${id}`, () => getDashboard(id))

  if (loading) {
    return <div className="flex items-center gap-2 text-sm text-muted"><Loader2 size={16} className="animate-spin" /> Loading dashboard...</div>
  }
  if (error) {
    return (
      <div role="alert" className="flex items-start gap-2 rounded-md border border-ink p-3 text-sm">
        <AlertTriangle size={16} className="mt-0.5 shrink-0" /> {error}
      </div>
    )
  }

  const t = data.totals
  const sev = data.severity_counts
  const dist = data.dependency_risk_distribution
  const score = data.risk_score
  const findingsLink = (s) => `/scans/${id}/findings?severity=${s}`

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight">Security dashboard</h1>
        <p className="mt-1 text-sm text-muted">
          Every number comes from this scan's stored results.{' '}
          <Link to={`/scans/${id}`} className="underline">scan details</Link> ·{' '}
          <Link to={`/scans/${id}/findings`} className="underline">all findings</Link> ·{' '}
          <Link to={`/scans/${id}/inventory`} className="underline">inventory</Link> ·{' '}
          <Link to={`/scans/${id}/graph`} className="underline">graph</Link>
        </p>
      </div>

      {data.status !== 'completed' && (
        <div className="flex items-start gap-2 rounded-md border border-ink p-3 text-sm">
          <AlertTriangle size={16} className="mt-0.5 shrink-0" />
          This scan is {pretty(data.status)}. Results may be incomplete.
        </div>
      )}

      <section className="card space-y-3">
        <div className="flex flex-wrap items-end justify-between gap-4">
          <div>
            <div className="text-xs uppercase tracking-wide text-muted">Overall risk score</div>
            <div className="text-5xl font-bold tabular-nums">
              {score ?? '-'}<span className="text-xl font-normal text-muted"> / 100</span>
            </div>
          </div>
          <div className="text-right">
            <div className="text-xs uppercase tracking-wide text-muted">Rating</div>
            <div className="text-2xl font-bold">{data.risk_label ?? 'Not scored'}</div>
          </div>
        </div>
        <div className="h-3 w-full overflow-hidden rounded border border-ink" role="img" aria-label={`Risk score ${score ?? 0} out of 100`}>
          <div className="h-full bg-ink" style={{ width: `${Math.min(100, score ?? 0)}%` }} />
        </div>
        <p className="text-xs text-muted">
          {data.risk_formula} This is an application-defined assessment, not a guarantee of security.
          A low score means few known issues were found, not that the project is safe.
        </p>
      </section>

      <div className="grid grid-cols-2 gap-3 sm:grid-cols-4 lg:grid-cols-6">
        <Stat label="Dependencies" value={t.dependencies} to={`/scans/${id}/inventory`} />
        <Stat label="Direct" value={t.direct} />
        <Stat label="Transitive" value={t.transitive} />
        <Stat label="Vulnerable packages" value={t.vulnerable_packages} />
        <Stat label="Critical" value={sev.critical} to={findingsLink('critical')} />
        <Stat label="High" value={sev.high} to={findingsLink('high')} />
        <Stat label="Medium" value={sev.medium} to={findingsLink('medium')} />
        <Stat label="Low" value={sev.low} to={findingsLink('low')} />
        <Stat label="Outdated (direct)" value={data.outdated} />
        <Stat label="Deprecated" value={data.deprecated} />
        <Stat label="Supply-chain warnings" value={data.supply_chain_warnings} />
        <Stat label="Total findings" value={t.findings} to={`/scans/${id}/findings`} />
      </div>

      <div className="grid gap-4 lg:grid-cols-3">
        <BarBlock
          title="Findings by severity"
          data={[
            { name: 'Critical', value: sev.critical, shade: 'critical' },
            { name: 'High', value: sev.high, shade: 'high' },
            { name: 'Medium', value: sev.medium, shade: 'medium' },
            { name: 'Low', value: sev.low, shade: 'low' },
          ]}
        />
        <BarBlock
          title="Direct vs transitive packages"
          data={[
            { name: 'Direct', value: t.direct, shade: 'high' },
            { name: 'Transitive', value: t.transitive, shade: 'low' },
          ]}
        />
        <BarBlock
          title="Packages by highest finding"
          note="Each package is counted once, under its most severe finding."
          data={[
            { name: 'Critical', value: dist.critical, shade: 'critical' },
            { name: 'High', value: dist.high, shade: 'high' },
            { name: 'Medium', value: dist.medium, shade: 'medium' },
            { name: 'Low', value: dist.low, shade: 'low' },
            { name: 'None', value: dist.none, shade: 'none' },
          ]}
        />
      </div>

      <div className="grid gap-4 lg:grid-cols-2">
        <section className="card space-y-2">
          <h3 className="text-sm font-semibold">Evidence quality</h3>
          <Row label="Confirmed (from an advisory or registry fact)">{data.evidence_counts.confirmed ?? 0}</Row>
          <Row label="Heuristic (warning sign, may be innocent)">{data.evidence_counts.heuristic ?? 0}</Row>
          <Row label="Missing evidence (absence is not proof)">{data.evidence_counts.missing_evidence ?? 0}</Row>
          <p className="text-xs text-muted">
            Heuristic and missing-evidence findings are never presented as confirmed attacks.
          </p>
        </section>

        <section className="card space-y-2">
          <h3 className="text-sm font-semibold">Riskiest packages (merge-sorted by score)</h3>
          {data.top_risky_packages.length === 0 && <p className="text-sm text-muted">No package has a finding.</p>}
          <ul>
            {data.top_risky_packages.map((p) => (
              <li key={p.dependency_id} className="flex items-center justify-between gap-3 border-b border-line py-2 text-sm last:border-b-0">
                <span className="min-w-0 truncate font-mono">{p.package}@{p.version || '?'}</span>
                <span className="flex shrink-0 items-center gap-2">
                  <span className="text-xs text-muted">{pretty(p.category)}</span>
                  <SeverityBadge severity={p.severity} />
                  <span className="w-10 text-right tabular-nums">{p.risk_score}</span>
                </span>
              </li>
            ))}
          </ul>
        </section>
      </div>

      <section className="card space-y-3">
        <h3 className="text-sm font-semibold">What this scan did and did not check</h3>
        <Coverage sec={data.security_coverage} />
        <p className="text-xs text-muted">
          "No known advisories" means OSV.dev has no record for that exact version. It is not proof the package is safe.
        </p>
      </section>
    </div>
  )
}
