import { useState } from 'react'
import StepControls from '../StepControls'
import { useRemote } from '../../hooks/useRemote'
import { useStepper } from '../../hooks/useStepper'
import { getBfs, getDfs } from '../../services/api'
import { Chips, Complexity, ErrorBox, Loading, Stat, StepBox, TargetForm, TruncatedNote } from './ui'

function describe(step, kind) {
  const src = step.source
  if (kind === 'bfs') {
    if (step.op === 'start') return `Start at ${step.node}. Put it in the queue.`
    if (step.op === 'dequeue') return `Take ${step.node} from the FRONT of the queue and visit it.`
    if (step.op === 'discover') return `${step.node} is new (found from ${src}). Add it to the BACK of the queue.`
    return `${step.node} (from ${src}) was already discovered. Ignore it.`
  }
  if (step.op === 'visit') return step.source ? `Go deeper: visit ${step.node} (from ${src}). Push it on the stack.` : `Start at ${step.node}. Push it on the stack.`
  if (step.op === 'back_edge') return `${src} points to ${step.node}, which is already on the current chain. That is a CYCLE.`
  if (step.op === 'finish') return `Every dependency of ${step.node} has been explored. Pop it from the stack.`
  return `${step.node} (from ${src}) is already finished. Skip it.`
}

// Rebuilds the state after step `index` by replaying the recorded steps.
function replay(steps, index, kind) {
  const visited = []
  let structure = []
  for (let i = 0; i <= index; i++) {
    const s = steps[i]
    if (kind === 'bfs' ? s.op === 'dequeue' : s.op === 'visit') visited.push(s.node)
    const live = kind === 'bfs' ? s.queue : s.stack
    if (live) structure = live
  }
  return { visited, structure }
}

function View({ data, kind }) {
  const total = data.steps.length
  const stepper = useStepper(total)
  if (total === 0) return <p className="text-sm text-muted">No steps were recorded.</p>
  const step = data.steps[stepper.index]
  const { visited, structure } = replay(data.steps, stepper.index, kind)

  return (
    <div className="space-y-4">
      <StepControls stepper={stepper} total={total} />
      <StepBox>{describe(step, kind)}</StepBox>
      <div className="grid gap-4 md:grid-cols-2">
        <section className="card space-y-2">
          <h3 className="text-sm font-semibold">
            {kind === 'bfs' ? 'Queue (front → back)' : 'Stack (bottom → top)'}
          </h3>
          <Chips items={structure} active={step.node} max={30} />
          <p className="text-xs text-muted">{step.queue_size ?? step.stack_size ?? 0} item(s) in the {kind === 'bfs' ? 'queue' : 'stack'}</p>
        </section>
        <section className="card space-y-2">
          <h3 className="text-sm font-semibold">Visited so far ({visited.length})</h3>
          <Chips items={visited} active={step.node} max={40} />
        </section>
      </div>
      <TruncatedNote show={data.steps_truncated} />

      <section className="card space-y-3">
        <h3 className="text-sm font-semibold">Full run result</h3>
        <div className="grid grid-cols-2 gap-4 sm:grid-cols-4">
          <Stat label="Nodes visited" value={data.visited_count} />
          <Stat label="Operations" value={data.operations} />
          <Stat label="V (nodes)" value={data.complexity.V} />
          <Stat label="E (edges)" value={data.complexity.E} />
        </div>
        <Complexity data={{ time: data.complexity.time, space: data.complexity.space }} />
        {kind === 'bfs' && data.target && (
          <div>
            <div className="mb-1 text-sm font-medium">
              Shortest path to {data.target}
              {data.path_length != null && ` (${data.path_length} edge${data.path_length === 1 ? '' : 's'})`}
            </div>
            {data.shortest_path ? (
              <p className="break-all font-mono text-xs">
                {data.shortest_path.map((n) => (n.version ? `${n.name}@${n.version}` : 'PROJECT')).join(' → ')}
              </p>
            ) : (
              <p className="text-sm text-muted">Not reachable from the root.</p>
            )}
          </div>
        )}
        {kind === 'dfs' && (
          <div className="text-sm">
            <span className="font-medium">Cycles: </span>
            {data.has_cycle ? `${data.cycles.length} found` : 'none found'}
            {data.cycles.slice(0, 3).map((c, i) => (
              <p key={i} className="mt-1 break-all font-mono text-xs text-muted">{c.join(' → ')}</p>
            ))}
          </div>
        )}
      </section>
    </div>
  )
}

export default function TraversalLab({ scanId, kind }) {
  const [target, setTarget] = useState('')
  const { loading, data, error } = useRemote(`${kind}|${scanId}|${target}`, () =>
    kind === 'bfs' ? getBfs(scanId, target) : getDfs(scanId),
  )
  return (
    <div className="space-y-4">
      {kind === 'bfs' && <TargetForm placeholder="Optional: package name or name@version to find its shortest path" onApply={setTarget} />}
      {loading && <Loading />}
      {error && <ErrorBox message={error} />}
      {data && <View key={`${kind}|${target}`} data={data} kind={kind} />}
    </div>
  )
}
