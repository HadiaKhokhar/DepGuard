import { AlertTriangle, Loader2 } from 'lucide-react'
import { useRemote } from '../hooks/useRemote'
import { getPaths } from '../services/api'

const nodeLabel = (n) => (n.version ? `${n.name}@${n.version}` : 'PROJECT')

export default function PackagePaths({ scanId, packageId }) {
  const { loading, data, error } = useRemote(`paths|${scanId}|${packageId}`, () => getPaths(scanId, packageId))

  return (
    <div>
      <h3 className="mb-1 text-sm font-semibold">Paths from the project root</h3>
      {loading && (
        <div className="flex items-center gap-2 text-sm text-muted"><Loader2 size={14} className="animate-spin" /> Computing...</div>
      )}
      {error && (
        <div className="flex items-start gap-2 text-sm"><AlertTriangle size={16} className="mt-0.5 shrink-0" /> {error}</div>
      )}
      {data && !data.reachable && <p className="text-sm text-muted">This package is not reachable from the project root.</p>}
      {data?.reachable && (
        <div className="space-y-2">
          <p className="text-xs text-muted">Shortest chain (BFS), then other chains found by DFS, shortest first (merge sort):</p>
          <ul className="space-y-1.5">
            {data.paths.map((path, i) => (
              <li key={i} className="rounded border border-line p-2 font-mono text-xs leading-relaxed">
                {path.map(nodeLabel).join(' → ')}
              </li>
            ))}
          </ul>
          {!data.paths_complete && (
            <p className="text-xs text-muted">Showing {data.max_paths} chains. More may exist.</p>
          )}
        </div>
      )}
    </div>
  )
}
