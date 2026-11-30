import { useMemo, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import {
  AlertTriangle, Circle, Diamond, Loader2, Maximize, Octagon, Search, Square, ZoomIn, ZoomOut,
} from 'lucide-react'
import GraphView from '../components/GraphView'
import { useDarkMode } from '../hooks/useDarkMode'
import { useRemote } from '../hooks/useRemote'
import { getGraph, getPaths } from '../services/api'

const label = (n) => (n.version ? `${n.name}@${n.version}` : n.name)

export default function GraphPage() {
  const { id } = useParams()
  const dark = useDarkMode()
  const [maxNodes, setMaxNodes] = useState(1500)
  const [filter, setFilter] = useState('all')
  const [query, setQuery] = useState('')
  const [selected, setSelected] = useState(null)
  const [view, setView] = useState({ id: 0, type: 'fit' })

  const graphState = useRemote(`graph|${id}|${maxNodes}`, () => getGraph(id, maxNodes))
  const pathKey = selected?.db_id ? `path|${id}|${selected.db_id}` : 'path|none'
  const pathState = useRemote(pathKey, () =>
    selected?.db_id ? getPaths(id, selected.db_id) : Promise.resolve(null),
  )

  const pathKeys = useMemo(
    () => pathState.data?.shortest_path?.map((n) => n.key) ?? null,
    [pathState.data],
  )
  const graph = graphState.data
  const matchCount = useMemo(() => {
    const q = query.trim().toLowerCase()
    return q && graph ? graph.nodes.filter((n) => n.label.toLowerCase().includes(q)).length : 0
  }, [graph, query])

  const zoom = (type) => setView((v) => ({ id: v.id + 1, type }))

  return (
    <div className="space-y-5">
      <div>
        <h1 className="text-2xl font-bold tracking-tight">Dependency graph</h1>
        <p className="mt-1 text-sm text-muted">
          Drawn from the real extracted relationships. An arrow A → B means "A depends on B".{' '}
          <Link to={`/scans/${id}`} className="underline">scan details</Link>
        </p>
      </div>

      {graphState.loading && (
        <div className="flex items-center gap-2 text-sm text-muted">
          <Loader2 size={16} className="animate-spin" /> Building graph...
        </div>
      )}
      {graphState.error && (
        <div role="alert" className="flex items-start gap-2 rounded-md border border-ink p-3 text-sm">
          <AlertTriangle size={16} className="mt-0.5 shrink-0" /> {graphState.error}
        </div>
      )}

      {graph && (
        <>
          <div className="grid grid-cols-2 gap-3 sm:grid-cols-5">
            {[
              ['Nodes', graph.stats.nodes],
              ['Edges', graph.stats.edges],
              ['Max depth', graph.stats.max_depth],
              ['Leaf packages', graph.stats.leaf_nodes],
              ['Cycles', graph.stats.has_cycle ? 'Found' : 'None'],
            ].map(([k, v]) => (
              <div key={k} className="card py-3">
                <div className="text-xs uppercase tracking-wide text-muted">{k}</div>
                <div className="text-2xl font-bold">{v}</div>
              </div>
            ))}
          </div>

          {graph.stats.has_cycle && (
            <div className="flex items-start gap-2 rounded-md border border-ink p-3 text-sm">
              <AlertTriangle size={16} className="mt-0.5 shrink-0" />
              <div>
                Dependency cycle detected by DFS. npm peer dependencies can legitimately form loops.
                <div className="mt-1 font-mono text-xs text-muted">{graph.stats.cycle_examples[0]?.join(' → ')}</div>
              </div>
            </div>
          )}
          {graph.truncated && (
            <div className="flex items-start gap-2 rounded-md border border-line p-3 text-sm">
              <AlertTriangle size={16} className="mt-0.5 shrink-0" />
              Showing the {graph.nodes.length} packages nearest the root out of {graph.total_nodes}.
              Raise the limit below to see more.
            </div>
          )}
          {graph.nodes.length <= 1 && (
            <div className="flex items-start gap-2 rounded-md border border-ink p-3 text-sm">
              <AlertTriangle size={16} className="mt-0.5 shrink-0" />
              This scan has no resolved dependencies, usually because the repository has no lockfile.
            </div>
          )}

          <div className="card space-y-3">
            <div className="grid gap-3 md:grid-cols-5">
              <div className="relative md:col-span-2">
                <Search size={16} className="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 text-muted" />
                <input
                  className="input pl-9"
                  placeholder="Search nodes..."
                  value={query}
                  onChange={(e) => setQuery(e.target.value)}
                  aria-label="Search nodes"
                />
              </div>
              <select className="input" value={filter} onChange={(e) => setFilter(e.target.value)} aria-label="Filter nodes">
                <option value="all">All packages</option>
                <option value="direct">Direct only</option>
                <option value="transitive">Transitive only</option>
              </select>
              <select
                className="input"
                value={maxNodes}
                onChange={(e) => { setMaxNodes(Number(e.target.value)); setSelected(null) }}
                aria-label="Maximum nodes"
              >
                <option value={300}>Up to 300 nodes</option>
                <option value={1500}>Up to 1500 nodes</option>
                <option value={5000}>Up to 5000 nodes</option>
              </select>
              <div className="flex gap-2">
                <button className="btn-secondary" onClick={() => zoom('in')} aria-label="Zoom in"><ZoomIn size={16} /></button>
                <button className="btn-secondary" onClick={() => zoom('out')} aria-label="Zoom out"><ZoomOut size={16} /></button>
                <button className="btn-secondary" onClick={() => zoom('fit')} aria-label="Fit to screen"><Maximize size={16} /></button>
              </div>
            </div>
            {query.trim() && <p className="text-sm text-muted">{matchCount} matching node(s), outlined in the graph.</p>}
          </div>

          <div className="grid gap-5 lg:grid-cols-[1fr_320px]">
            <div className="h-[620px] overflow-hidden rounded-lg border border-line bg-page">
              <GraphView
                graph={graph}
                dark={dark}
                filter={filter}
                query={query}
                pathKeys={pathKeys}
                viewCommand={view}
                onSelect={setSelected}
              />
            </div>

            <aside className="space-y-4">
              <section className="card space-y-2 text-sm">
                <h2 className="font-semibold">Legend</h2>
                <div className="flex items-center gap-2"><Diamond size={16} /> Project root</div>
                <div className="flex items-center gap-2"><Square size={16} fill="currentColor" /> Direct dependency</div>
                <div className="flex items-center gap-2"><Circle size={16} /> Transitive dependency</div>
                <div className="flex items-center gap-2"><Circle size={16} strokeDasharray="3 3" /> Development (dashed outline)</div>
                <div className="flex items-center gap-2"><Octagon size={16} /> Package with a known vulnerability or malicious record</div>                <p className="text-xs text-muted">Click a node to highlight its shortest path from the root (BFS).</p>
              </section>

              <section className="card space-y-3 text-sm">
                <h2 className="font-semibold">Selected package</h2>
                {!selected && <p className="text-muted">Click a node to see its details.</p>}
                {selected && (
                  <>
                    <div>
                      <div className="break-all font-mono font-semibold">{selected.label}</div>
                      <div className="mt-1 text-muted">
                        {selected.kind === 'root'
                          ? 'The project itself'
                          : `${selected.direct ? 'Direct' : 'Transitive'} · ${selected.scope} · depth ${selected.depth ?? 'unreachable'}`}
                      </div>
                    </div>
                    {pathState.loading && selected.db_id && (
                      <div className="flex items-center gap-2 text-muted"><Loader2 size={14} className="animate-spin" /> Finding paths...</div>
                    )}
                    {pathState.error && <p>{pathState.error}</p>}
                    {pathState.data?.shortest_path && (
                      <div>
                        <div className="mb-1 font-medium">Shortest path (BFS)</div>
                        <ol className="space-y-1 font-mono text-xs">
                          {pathState.data.shortest_path.map((n, i) => (
                            <li key={`${n.key}-${i}`} style={{ paddingLeft: `${i * 10}px` }}>
                              {i > 0 && '↳ '}{n.version ? label(n) : 'PROJECT'}
                            </li>
                          ))}
                        </ol>
                        <p className="mt-2 text-xs text-muted">
                          {pathState.data.paths.length} chain(s) found{pathState.data.paths_complete ? '' : ' (search limited, more may exist)'}.
                        </p>
                      </div>
                    )}
                  </>
                )}
              </section>
            </aside>
          </div>
        </>
      )}
    </div>
  )
}
