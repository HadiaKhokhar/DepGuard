import StepControls from '../StepControls'
import { useRemote } from '../../hooks/useRemote'
import { useStepper } from '../../hooks/useStepper'
import { getTopo } from '../../services/api'
import { Chips, Complexity, ErrorBox, Loading, Stat, StepBox, TruncatedNote } from './ui'

function describe(s) {
  if (s.op === 'init') return 'Find every node with in-degree 0 (nothing points to it) and put them in the queue.'
  if (s.op === 'output') return `Take ${s.node} from the queue and add it to the output order.`
  if (s.op === 'decrement') return `Remove the edge ${s.source} → ${s.node}: in-degree of ${s.node} becomes ${s.indegree}.`
  return `${s.node} now has in-degree 0, so it joins the queue.`
}

function replay(data, index) {
  const indegree = { ...data.initial_indegrees }
  const output = []
  let queue = []
  for (let i = 0; i <= index; i++) {
    const s = data.steps[i]
    if (s.op === 'decrement') indegree[s.node] = s.indegree
    if (s.queue) queue = s.queue
    if (s.op === 'output') output.push(s.node)
  }
  return { indegree, output, queue }
}

function View({ data }) {
  const total = data.steps.length
  const stepper = useStepper(total)
  if (total === 0) return <p className="text-sm text-muted">The graph is empty.</p>
  const step = data.steps[stepper.index]
  const { indegree, output, queue } = replay(data, stepper.index)
  const shown = Object.keys(data.initial_indegrees)

  return (
    <div className="space-y-4">
      <StepControls stepper={stepper} total={total} />
      <StepBox>{describe(step)}</StepBox>
      <div className="grid gap-4 md:grid-cols-2">
        <section className="card space-y-2">
          <h3 className="text-sm font-semibold">Processing queue</h3>
          <Chips items={queue} active={step.node} max={30} />
        </section>
        <section className="card space-y-2">
          <h3 className="text-sm font-semibold">Output order so far ({output.length})</h3>
          <Chips items={output} active={step.node} max={40} />
        </section>
      </div>
      <section className="card space-y-2">
        <h3 className="text-sm font-semibold">In-degree of each node</h3>
        <div className="flex flex-wrap gap-1.5">
          {shown.map((k) => (
            <span
              key={k}
              className={
                'rounded border px-2 py-0.5 font-mono text-xs ' +
                (k === step.node ? 'border-ink bg-ink text-page' : indegree[k] === 0 ? 'border-ink' : 'border-line text-muted')
              }
            >
              {k}: {indegree[k]}
            </span>
          ))}
        </div>
        {data.complexity.V > shown.length && (
          <p className="text-xs text-muted">Showing the first {shown.length} of {data.complexity.V} nodes.</p>
        )}
      </section>
      <TruncatedNote show={data.steps_truncated} />

      <section className="card space-y-3">
        <h3 className="text-sm font-semibold">Full run result</h3>
        <div className="grid grid-cols-2 gap-4 sm:grid-cols-4">
          <Stat label="Nodes output" value={data.output_count} />
          <Stat label="Operations" value={data.operations} />
          <Stat label="V" value={data.complexity.V} />
          <Stat label="E" value={data.complexity.E} />
        </div>
        <Complexity data={{ time: data.complexity.time, space: data.complexity.space }} />
        <p className="text-sm">
          <span className="font-medium">Cycle check: </span>
          {data.has_cycle
            ? `A cycle exists: ${data.remaining_count} node(s) could never reach in-degree 0.`
            : 'Every node was output, so the graph has no cycle.'}
        </p>
        {data.has_cycle && <Chips items={data.remaining} max={20} />}
        <div>
          <div className="mb-1 text-sm font-medium">Install order preview (dependencies first = reversed output)</div>
          <Chips items={data.install_order_preview} max={20} />
        </div>
      </section>
    </div>
  )
}

export default function TopoLab({ scanId }) {
  const { loading, data, error } = useRemote(`topo|${scanId}`, () => getTopo(scanId))
  return (
    <div className="space-y-4">
      {loading && <Loading />}
      {error && <ErrorBox message={error} />}
      {data && <View data={data} />}
    </div>
  )
}
