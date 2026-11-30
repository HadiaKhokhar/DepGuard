import { useEffect, useState } from 'react'
import { AlertTriangle, Loader2, X } from 'lucide-react'
import { errorMessage, getDependency } from '../services/api'
import { EvidenceBadge, SeverityBadge } from './Badges'
import PackagePaths from './PackagePaths'

function Field({ label, children }) {
  return (
    <div>
      <dt className="text-xs uppercase tracking-wide text-muted">{label}</dt>
      <dd className="mt-0.5 break-all text-sm">{children || <span className="text-muted">Not available</span>}</dd>
    </div>
  )
}

function PackageList({ title, items, onOpen, emptyText }) {
  return (
    <div>
      <h3 className="mb-1 text-sm font-semibold">{title} ({items.length})</h3>
      {items.length === 0 ? (
        <p className="text-sm text-muted">{emptyText}</p>
      ) : (
        <ul className="max-h-48 overflow-y-auto rounded-md border border-line">
          {items.map((p, i) => (
            <li key={`${p.id}-${i}`} className="border-b border-line last:border-b-0">
              <button
                onClick={() => onOpen(p.id)}
                className="flex w-full items-center justify-between gap-3 px-3 py-2 text-left text-sm hover:bg-surface"
              >
                <span className="truncate font-mono">{p.name}@{p.version || '?'}</span>
                <span className="shrink-0 text-xs text-muted">{p.requested_range || ''}</span>
              </button>
            </li>
          ))}
        </ul>
      )}
    </div>
  )
}

const STATUS_TEXT = {
  vulnerable: 'Known vulnerabilities found',
  none_known: 'No known advisories (OSV.dev)',
  check_failed: 'Check failed',
  not_checked: 'Not checked',
}

const EMPTY_VULN_TEXT = {
  none_known: 'OSV.dev has no advisory for this exact version. That is not proof the package is safe.',
  check_failed: 'The OSV.dev lookup failed for this package, so its status is unknown.',
  not_checked: 'This package was not checked, usually because no exact version could be resolved.',
}

function registryText(d) {
  const state = d.extra?.registry
  if (state === 'checked') return 'Checked'
  if (state === 'failed') return 'Lookup failed'
  if (state === 'not_found') return 'Not found in registry'
  if (state === 'skipped_non_npm_source') return 'Skipped (non-npm source)'
  return 'Not checked (Full or Audit scan only)'
}

export default function DependencyDrawer({ scanId, packageId, onClose, onOpen }) {
  // Each result remembers WHICH package it belongs to. "Loading" is then derived:
  // if the stored result is for a different package, we are still waiting.
  const [result, setResult] = useState({ packageId: null, data: null, error: '' })

  useEffect(() => {
    let cancelled = false
    getDependency(scanId, packageId)
      .then((data) => !cancelled && setResult({ packageId, data, error: '' }))
      .catch((err) => !cancelled && setResult({ packageId, data: null, error: errorMessage(err) }))
    return () => { cancelled = true }
  }, [scanId, packageId])

  useEffect(() => {
    const onKey = (e) => e.key === 'Escape' && onClose()
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [onClose])

  const current = result.packageId === packageId
  const state = {
    loading: !current,
    data: current ? result.data : null,
    error: current ? result.error : '',
  }
  const d = state.data

  return (
    <div className="fixed inset-0 z-50 flex justify-end" role="dialog" aria-modal="true" aria-label="Dependency details">
      <div className="absolute inset-0 bg-black/50" onClick={onClose} />
      <aside className="relative h-full w-full max-w-lg overflow-y-auto border-l border-line bg-page p-6 shadow-lg">
        <button className="btn-secondary absolute right-4 top-4" onClick={onClose} aria-label="Close details">
          <X size={16} />
        </button>

        {state.loading && (
          <div className="flex items-center gap-2 text-sm text-muted">
            <Loader2 size={16} className="animate-spin" /> Loading...
          </div>
        )}
        {state.error && (
          <div role="alert" className="flex items-start gap-2 text-sm">
            <AlertTriangle size={18} className="mt-0.5 shrink-0" /> {state.error}
          </div>
        )}

        {d && (
          <div className="space-y-5">
            <div className="pr-14">
              <h2 className="break-all text-xl font-bold">{d.name}</h2>
              <p className="font-mono text-sm text-muted">{d.resolved_version || 'version unresolved'}</p>
            </div>

            <dl className="grid grid-cols-2 gap-4">
              <Field label="Type">{d.is_direct ? 'Direct dependency' : 'Transitive dependency'}</Field>
              <Field label="Scope">{d.scope}</Field>
              <Field label="Requested range">{d.requested_version}</Field>
              <Field label="Ecosystem">{d.ecosystem}</Field>
              <Field label="License">{d.license}</Field>
              <Field label="Vulnerability status">{STATUS_TEXT[d.vulnerability_status]}</Field>
            </dl>

            <section className="space-y-3">
              <h3 className="text-sm font-semibold">Maintenance and provenance</h3>
              <dl className="grid grid-cols-2 gap-4">
                <Field label="Registry check">{registryText(d)}</Field>
                <Field label="Latest version">{d.latest_version}</Field>
                <Field label="Deprecated">
                  {d.is_deprecated == null ? 'Not checked' : d.is_deprecated ? 'Yes' : 'No'}
                </Field>
                <Field label="Provenance">{d.extra?.provenance}</Field>
              </dl>
              {d.extra?.provenance_note && <p className="text-xs text-muted">{d.extra.provenance_note}</p>}
              {d.extra?.deprecation_message && <p className="text-sm">Deprecation notice: {d.extra.deprecation_message}</p>}
            </section>

            <section className="space-y-2">
              <h3 className="text-sm font-semibold">Vulnerabilities ({d.vulnerabilities.length})</h3>
              {d.vulnerabilities.length === 0 && (
                <p className="text-sm text-muted">{EMPTY_VULN_TEXT[d.vulnerability_status] || EMPTY_VULN_TEXT.not_checked}</p>
              )}
              <ul className="space-y-2">
                {d.vulnerabilities.map((v) => (
                  <li key={v.id} className="space-y-1 rounded border border-line p-3 text-sm">
                    <div className="flex flex-wrap items-center gap-2">
                      <SeverityBadge severity={v.severity} />
                      <span className="font-mono text-xs">{v.osv_id}{v.cve_id && v.cve_id !== v.osv_id ? ` · ${v.cve_id}` : ''}</span>
                      {v.is_malicious && <span className="badge-critical">Malicious</span>}
                    </div>
                    <p>{v.summary || 'No summary provided.'}</p>
                    <p className="text-xs text-muted">
                      Fixed in: {v.fixed_version || 'no fixed version listed'}
                      {v.cvss_score != null && ` · CVSS ${v.cvss_score}`}
                    </p>
                    {v.references?.slice(0, 3).map((r) => (
                      <a key={r.url} href={r.url} target="_blank" rel="noopener noreferrer" className="block break-all text-xs underline">
                        {r.url}
                      </a>
                    ))}
                  </li>
                ))}
              </ul>
            </section>

            {d.findings.length > 0 && (
              <section className="space-y-2">
                <h3 className="text-sm font-semibold">Findings ({d.findings.length})</h3>
                <ul className="space-y-2">
                  {d.findings.map((f) => (
                    <li key={f.id} className="space-y-1 rounded border border-line p-3 text-sm">
                      <div className="flex flex-wrap items-center gap-2">
                        <SeverityBadge severity={f.severity} />
                        <EvidenceBadge type={f.evidence_type} />
                        <span className="ml-auto text-xs tabular-nums text-muted">score {f.risk_score}</span>
                      </div>
                      <div className="font-medium">{f.title}</div>
                      <p className="text-xs text-muted">{f.remediation}</p>
                    </li>
                  ))}
                </ul>
              </section>
            )}

            <dl className="space-y-3">
              <Field label="Source">{d.source}</Field>
              <Field label="Integrity hash">{d.integrity}</Field>
            </dl>

            <PackageList
              title="Required by"
              items={d.parents}
              onOpen={onOpen}
              emptyText={d.is_direct ? 'Only the project root.' : 'No parents recorded.'}
            />
            <PackageList title="Depends on" items={d.children} onOpen={onOpen} emptyText="No dependencies of its own." />

            <PackagePaths scanId={scanId} packageId={packageId} />

            <p className="text-xs text-muted">
              A hash proves the file matches the lockfile, not that the package is safe.
            </p>
          </div>
        )}
      </aside>
    </div>
  )
}
