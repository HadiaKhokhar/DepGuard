const SEVERITY_CLASS = {
  critical: 'badge-critical',
  high: 'badge-high',
  medium: 'badge-medium',
  low: 'badge-low',
}

// Severity: grayscale shade AND a text label, never colour alone.
export function SeverityBadge({ severity }) {
  return <span className={SEVERITY_CLASS[severity] || 'badge'}>{severity || 'unknown'}</span>
}

const EVIDENCE = {
  confirmed: { label: 'Confirmed', cls: 'border-ink bg-ink text-page' },
  heuristic: { label: 'Heuristic', cls: 'border-ink border-dashed' },
  missing_evidence: { label: 'Missing evidence', cls: 'border-gray-500 border-dotted text-muted' },
}

// Evidence type: solid / dashed / dotted border so the difference is not colour-based.
export function EvidenceBadge({ type }) {
  const e = EVIDENCE[type]
  if (!e) return null
  return (
    <span className={`inline-flex items-center rounded border px-2 py-0.5 text-xs font-semibold uppercase tracking-wide ${e.cls}`}>
      {e.label}
    </span>
  )
}
