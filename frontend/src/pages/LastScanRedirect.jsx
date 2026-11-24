import { Link, Navigate } from 'react-router-dom'
import { lastScanId } from '../utils/scan'

// Sidebar links like "Dependencies" have no scan id in their URL.
// This sends the user to the most recently viewed scan, or explains there is none.
export default function LastScanRedirect({ page, title }) {
  const id = lastScanId()
  if (id) return <Navigate to={`/scans/${id}/${page}`} replace />
  return (
    <div className="mx-auto max-w-2xl">
      <h1 className="mb-6 text-2xl font-bold tracking-tight">{title}</h1>
      <div className="card">
        <p className="text-sm text-muted">No scan yet. Scan a repository first and its results will appear here.</p>
        <Link to="/" className="btn-primary mt-4">Scan a repository</Link>
      </div>
    </div>
  )
}
