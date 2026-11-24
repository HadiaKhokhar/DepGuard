import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { AlertTriangle, Loader2, Search } from 'lucide-react'
import { createScan, errorMessage } from '../services/api'
import { rememberScan } from '../utils/scan'

const CONFIGS = [
  { value: 'quick', label: 'Quick Scan', text: 'Dependencies and known vulnerabilities.' },
  { value: 'full', label: 'Full Scan', text: 'Adds supply-chain checks (Phase 4).' },
  { value: 'audit', label: 'Dependency Audit', text: 'Full scan plus license review (Phase 4).' },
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
      const scan = await createScan({
        repository_url: url.trim(),
        branch: branch.trim() || null,
        config,
      })
      rememberScan(scan.id)
      navigate(`/scans/${scan.id}`)
    } catch (err) {
      setError(errorMessage(err))
      setBusy(false)
    }
  }

  return (
    <form onSubmit={submit} className="card space-y-4" noValidate>
      <div>
        <label htmlFor="repo-url" className="mb-1 block text-sm font-medium">
          Public GitHub repository
        </label>
        <input
          id="repo-url"
          className="input"
          placeholder="https://github.com/owner/repository"
          value={url}
          onChange={(e) => setUrl(e.target.value)}
          autoComplete="off"
          spellCheck={false}
        />
      </div>

      <div>
        <label htmlFor="repo-branch" className="mb-1 block text-sm font-medium">
          Branch <span className="font-normal text-muted">(optional, defaults to the repository default)</span>
        </label>
        <input
          id="repo-branch"
          className="input"
          placeholder="main"
          value={branch}
          onChange={(e) => setBranch(e.target.value)}
          autoComplete="off"
          spellCheck={false}
        />
      </div>

      <fieldset>
        <legend className="mb-2 text-sm font-medium">Scan configuration</legend>
        <div className="grid gap-3 sm:grid-cols-3">
          {CONFIGS.map((c) => (
            <label
              key={c.value}
              className={
                'cursor-pointer rounded-md border p-3 text-sm transition-colors ' +
                (config === c.value ? 'border-ink bg-page' : 'border-line hover:bg-page')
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
              <div className="mt-1 text-xs text-muted">{c.text}</div>
            </label>
          ))}
        </div>
      </fieldset>

      {error && (
        <div role="alert" className="flex items-start gap-2 rounded-md border border-ink p-3 text-sm">
          <AlertTriangle size={18} className="mt-0.5 shrink-0" />
          <span>{error}</span>
        </div>
      )}

      <button type="submit" className="btn-primary" disabled={busy}>
        {busy ? <Loader2 size={16} className="animate-spin" /> : <Search size={16} />}
        {busy ? 'Starting scan...' : 'Start scan'}
      </button>
    </form>
  )
}
