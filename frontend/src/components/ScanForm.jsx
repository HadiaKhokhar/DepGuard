import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { AlertTriangle, Loader2, Search } from 'lucide-react'
import { createScan, errorMessage } from '../services/api'
import { rememberScan } from '../utils/scan'

const CONFIGS = [
  { value: 'quick', label: 'Quick Scan', text: 'Dependencies and known vulnerabilities' },
  { value: 'full', label: 'Full Scan', text: 'Adds supply-chain checks' },
  { value: 'audit', label: 'Dependency Audit', text: 'Full scan plus license review' },
]

export default function ScanForm() {
  const navigate = useNavigate()
  const [url, setUrl] = useState('')
  const [branch, setBranch] = useState('')
  const [config, setConfig] = useState('quick')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')

  async function submit(event) {
    event.preventDefault()
    setError('')
    if (!url.trim()) {
      setError('Enter a GitHub repository URL.')
      return
    }
    setBusy(true)
    try {
      const scan = await createScan({ repository_url: url.trim(), branch: branch.trim() || null, config })
      rememberScan(scan.id)
      navigate(`/scans/${scan.id}`)
    } catch (err) {
      setError(errorMessage(err))
      setBusy(false)
    }
  }

  return (
    <form onSubmit={submit} className="w-full space-y-4" noValidate>
      <div className="flex flex-col gap-3 sm:flex-row">
        <div className="relative flex-1">
          <Search size={20} className="pointer-events-none absolute left-4 top-1/2 -translate-y-1/2 text-muted" />
          <input
            id="repo-url"
            aria-label="Public GitHub repository URL"
            className="h-14 w-full rounded-lg border-2 border-ink bg-page pl-12 pr-4 text-base text-ink shadow-sm placeholder:text-muted focus:border-accent"
            placeholder="https://github.com/owner/repository"
            value={url}
            onChange={(e) => setUrl(e.target.value)}
            autoComplete="off"
            spellCheck={false}
          />
        </div>
        <button type="submit" className="btn-primary h-14 px-8 text-base" disabled={busy}>
          {busy ? <Loader2 size={18} className="animate-spin" /> : <Search size={18} />}
          {busy ? 'Starting...' : 'Scan'}
        </button>
      </div>

      <div className="grid gap-3 sm:grid-cols-[200px_1fr]">
        <input
          aria-label="Branch (optional)"
          className="w-full rounded-md border border-gray-500 bg-page px-3 py-2 text-sm text-ink placeholder:text-muted"
          placeholder="Branch (optional)"
          value={branch}
          onChange={(e) => setBranch(e.target.value)}
          autoComplete="off"
          spellCheck={false}
        />
        <fieldset className="grid gap-2 sm:grid-cols-3">
          <legend className="sr-only">Scan configuration</legend>
          {CONFIGS.map((c) => (
            <label
              key={c.value}
              className={
                'cursor-pointer rounded-md border px-3 py-2 text-sm transition-colors ' +
                (config === c.value ? 'border-accent ring-1 ring-accent' : 'border-gray-500 hover:bg-surface')
              }
            >
              <input
                type="radio"
                name="config"
                value={c.value}
                checked={config === c.value}
                onChange={() => setConfig(c.value)}
                className="sr-only"
              />
              <div className="font-semibold">{c.label}</div>
              <div className="text-xs text-muted">{c.text}</div>
            </label>
          ))}
        </fieldset>
      </div>

      {error && (
        <div role="alert" className="flex items-start gap-2 rounded-md border border-bad p-3 text-sm text-bad">
          <AlertTriangle size={18} className="mt-0.5 shrink-0" />
          <span>{error}</span>
        </div>
      )}
    </form>
  )
}
