import { useEffect, useState } from 'react'
import { CheckCircle2, Loader2, RefreshCw, XCircle } from 'lucide-react'
import { getDbHealth, getHealth } from '../services/api'

const LOADING = { state: 'loading', detail: 'Checking...' }

// Status is shown with an icon AND a text label, never by color.
function StatusRow({ label, status }) {
    return (
        <li className="flex items-start justify-between gap-4 border-b border-line py-3 last:border-b-0">
            <div>
                <div className="font-medium">{label}</div>
                <div className="text-sm text-muted">{status.detail}</div>
            </div>
            <div className="flex items-center gap-2 text-sm font-semibold uppercase tracking-wide">
                {status.state === 'loading' && <Loader2 size={18} className="animate-spin" />}
                {status.state === 'ok' && <CheckCircle2 size={18} className="text-good" />}
                {status.state === 'error' && <XCircle size={18} className="text-bad" />}
                {status.state === 'loading' ? 'Checking' : status.state === 'ok' ? 'Online' : 'Offline'}
            </div>
        </li>
    )
}

// Asks the backend for its status and the database status.
// Returns two status objects, one for each layer.
async function runChecks() {
    let backend
    let database

    try {
        const h = await getHealth()
        backend = { state: 'ok', detail: `${h.app} v${h.version} (${h.environment})` }
    } catch {
        backend = {
            state: 'error',
            detail: 'Cannot reach the backend. Is uvicorn running on port 8000?',
        }
    }

    try {
        await getDbHealth()
        database = { state: 'ok', detail: 'PostgreSQL connection works' }
    } catch (err) {
        database = {
            state: 'error',
            detail: err.response
                ? 'Backend is running but the database is unavailable'
                : 'Unknown, because the backend is unreachable',
        }
    }

    return { backend, database }
}

export default function StatusPanel() {
    const [backend, setBackend] = useState(LOADING)
    const [database, setDatabase] = useState(LOADING)

    // Runs once when the component first appears.
    useEffect(() => {
        let cancelled = false
        runChecks().then((result) => {
            if (cancelled) return
            setBackend(result.backend)
            setDatabase(result.database)
        })
        return () => {
            cancelled = true
        }
    }, [])

    // Runs when the user clicks "Re-check".
    async function recheck() {
        setBackend(LOADING)
        setDatabase(LOADING)
        const result = await runChecks()
        setBackend(result.backend)
        setDatabase(result.database)
    }

    return (
        <section className="card">
            <div className="mb-2 flex items-center justify-between">
                <h2 className="text-lg font-semibold">System status</h2>
                <button className="btn-secondary" onClick={recheck}>
                    <RefreshCw size={16} />
                    Re-check
                </button>
            </div>
            <ul>
                <StatusRow
                    label="Frontend"
                    status={{ state: 'ok', detail: 'React + Vite + Tailwind' }}
                />
                <StatusRow label="Backend API" status={backend} />
                <StatusRow label="Database" status={database} />
            </ul>
        </section>
    )
}