import { useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import BinarySearchLab from '../components/lab/BinarySearchLab'
import HeapLab from '../components/lab/HeapLab'
import MergeSortLab from '../components/lab/MergeSortLab'
import TopoLab from '../components/lab/TopoLab'
import TraversalLab from '../components/lab/TraversalLab'

const TABS = [
  { key: 'bfs', label: 'BFS', blurb: 'Breadth-first search with a queue. DepGuard uses it to find the SHORTEST dependency path from the project root to any package: the first time BFS reaches a node is along the fewest edges.' },
  { key: 'dfs', label: 'DFS', blurb: 'Depth-first search with an explicit stack. DepGuard uses it to follow dependency chains to their end and to detect cycles (an edge back into the current chain).' },
  { key: 'topo', label: 'Topological Sort', blurb: "Kahn's algorithm. Produces an order where parents come before the packages they depend on, and detects cycles when some nodes can never reach in-degree 0." },
  { key: 'heap', label: 'Priority Queue', blurb: 'A hand-written binary min-heap. In Phase 4 it orders real findings by severity and risk. For now it prioritizes real packages: most dependents first, then shallowest.' },
  { key: 'merge', label: 'Merge Sort', blurb: 'Divide and conquer, O(n log n), stable. DepGuard uses it to sort packages, paths and (later) findings, and to build the sorted index that binary search needs.' },
  { key: 'search', label: 'Binary Search', blurb: 'Halves the search range each step on a sorted package index: O(log n) compared with O(n) for linear search.' },
]

export default function AlgorithmLabPage() {
  const { id } = useParams()
  const [tab, setTab] = useState('bfs')
  const current = TABS.find((t) => t.key === tab)

  return (
    <div className="space-y-5">
      <div>
        <h1 className="text-2xl font-bold tracking-tight">Algorithm Lab</h1>
        <p className="mt-1 text-sm text-muted">
          Each replay is the real, recorded execution on this scan's dependency graph.{' '}
          <Link to={`/scans/${id}`} className="underline">scan details</Link>
        </p>
      </div>

      <div className="flex flex-wrap gap-2" role="tablist">
        {TABS.map((t) => (
          <button
            key={t.key}
            role="tab"
            aria-selected={tab === t.key}
            onClick={() => setTab(t.key)}
            className={tab === t.key ? 'btn-primary' : 'btn-secondary'}
          >
            {t.label}
          </button>
        ))}
      </div>

      <p className="text-sm text-muted">{current.blurb}</p>

      {tab === 'bfs' && <TraversalLab key="bfs" scanId={id} kind="bfs" />}
      {tab === 'dfs' && <TraversalLab key="dfs" scanId={id} kind="dfs" />}
      {tab === 'topo' && <TopoLab scanId={id} />}
      {tab === 'heap' && <HeapLab scanId={id} />}
      {tab === 'merge' && <MergeSortLab scanId={id} />}
      {tab === 'search' && <BinarySearchLab scanId={id} />}
    </div>
  )
}
