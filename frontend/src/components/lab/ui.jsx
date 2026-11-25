import { useState } from 'react'
import { AlertTriangle, Loader2 } from 'lucide-react'

export function Loading() {
  return (
    <div className="flex items-center gap-2 text-sm text-muted">
      <Loader2 size={16} className="animate-spin" /> Running the algorithm on the scan...
    </div>
  )
}

export function ErrorBox({ message }) {
  return (
    <div role="alert" className="flex items-start gap-2 rounded-md border border-ink p-3 text-sm">
      <AlertTriangle size={16} className="mt-0.5 shrink-0" /> {message}
    </div>
  )
}

export function Stat({ label, value }) {
  return (
    <div>
      <div className="text-xs uppercase tracking-wide text-muted">{label}</div>
      <div className="text-xl font-bold">{value}</div>
    </div>
  )
}

export function Chips({ items, active, max = 60, empty = '(empty)' }) {
  if (!items || items.length === 0) return <p className="text-sm text-muted">{empty}</p>
  return (
    <div className="flex flex-wrap gap-1.5">
      {items.slice(0, max).map((x, i) => (
        <span
          key={`${x}-${i}`}
          className={
            'rounded border px-2 py-0.5 font-mono text-xs ' +
            (x === active ? 'border-ink bg-ink text-page' : 'border-line')
          }
        >
          {String(x)}
        </span>
      ))}
      {items.length > max && <span className="text-xs text-muted">+{items.length - max} more</span>}
    </div>
  )
}

export function Complexity({ data }) {
  return (
    <div className="flex flex-wrap gap-x-6 gap-y-1 text-sm">
      {Object.entries(data).map(([k, v]) => (
        <span key={k}>
          <span className="text-muted">{k}: </span>
          <span className="font-mono font-semibold">{String(v)}</span>
        </span>
      ))}
    </div>
  )
}

export function StepBox({ children }) {
  return <div className="rounded-md border border-ink p-3 text-sm">{children}</div>
}

export function TargetForm({ placeholder, onApply }) {
  const [draft, setDraft] = useState('')
  return (
    <form
      onSubmit={(e) => { e.preventDefault(); onApply(draft.trim()) }}
      className="flex gap-2"
    >
      <input className="input" placeholder={placeholder} value={draft} onChange={(e) => setDraft(e.target.value)} />
      <button type="submit" className="btn-secondary shrink-0">Run</button>
    </form>
  )
}

export function TruncatedNote({ show }) {
  if (!show) return null
  return (
    <p className="text-xs text-muted">
      Replay shows the first recorded steps only. The totals above come from the complete run.
    </p>
  )
}
