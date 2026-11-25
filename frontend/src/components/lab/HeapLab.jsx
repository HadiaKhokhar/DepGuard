import { useState } from 'react'
import StepControls from '../StepControls'
import { useRemote } from '../../hooks/useRemote'
import { useStepper } from '../../hooks/useStepper'
import { getHeap } from '../../services/api'
import { Chips, Complexity, ErrorBox, Loading, Stat, StepBox } from './ui'

function levels(heap) {
  const rows = []
  let start = 0
  let size = 1
  while (start < heap.length) {
    rows.push(heap.slice(start, start + size).map((h, i) => ({ ...h, index: start + i })))
    start += size
    size *= 2
  }
  return rows
}

function describe(s) {
  if (s.op === 'insert') return `Insert ${s.item}: add it at the end of the array, then sift UP while it is more urgent than its parent.`
  return `Extract the root ${s.item} (most urgent). Move the last item to the root, then sift DOWN.`
}

function View({ data }) {
  const total = data.steps.length
  const stepper = useStepper(total)
  const step = data.steps[stepper.index]
  const removed = data.steps.slice(0, stepper.index + 1).filter((s) => s.op === 'extract').map((s) => s.item)
  const heap = step.heap

  return (
    <div className="space-y-4">
      <StepControls stepper={stepper} total={total} />
      <StepBox>{describe(step)}</StepBox>
      <div className="grid grid-cols-2 gap-4 sm:grid-cols-4">
        <Stat label="Heap size" value={heap.length} />
        <Stat label="Comparisons" value={step.comparisons} />
        <Stat label="Swaps" value={step.swaps} />
        <div>
          <div className="text-xs uppercase tracking-wide text-muted">Next to process</div>
          <div className="break-all font-mono text-sm font-semibold">{heap[0]?.item ?? '(heap empty)'}</div>
        </div>
      </div>

      <section className="card space-y-3 overflow-x-auto">
        <h3 className="text-sm font-semibold">Heap as a tree (parent of i = (i−1)/2)</h3>
        {heap.length === 0 && <p className="text-sm text-muted">The heap is empty.</p>}
        {levels(heap).map((row, depth) => (
          <div key={depth} className="flex min-w-max justify-center gap-2">
            {row.map((h) => (
              <div
                key={h.index}
                title={`dependents ${-h.priority[0]} · depth ${h.priority[1]}`}
                className={
                  'rounded border px-2 py-1 text-center font-mono text-xs ' +
                  (h.item === step.item && step.op === 'insert' ? 'border-ink bg-ink text-page' : 'border-line')
                }
              >
                <div className="max-w-32 truncate">{h.item}</div>
                <div className="text-[10px] opacity-70">[{h.index}] · {-h.priority[0]} dep · d{h.priority[1]}</div>
              </div>
            ))}
          </div>
        ))}
      </section>

      <section className="card space-y-2">
        <h3 className="text-sm font-semibold">Heap as an array</h3>
        <Chips items={heap.map((h) => h.item)} active={step.op === 'insert' ? step.item : null} max={30} />
      </section>
      <section className="card space-y-2">
        <h3 className="text-sm font-semibold">Extracted so far, in priority order ({removed.length})</h3>
        <Chips items={removed} active={step.op === 'extract' ? step.item : null} max={30} empty="Nothing extracted yet" />
      </section>

      <section className="card space-y-2">
        <p className="text-sm text-muted">{data.description}</p>
        <Complexity data={data.complexity} />
      </section>
    </div>
  )
}

export default function HeapLab({ scanId }) {
  const [count, setCount] = useState(8)
  const { loading, data, error } = useRemote(`heap|${scanId}|${count}`, () => getHeap(scanId, count))
  return (
    <div className="space-y-4">
      <select className="input w-auto" value={count} onChange={(e) => setCount(Number(e.target.value))} aria-label="Number of packages">
        {[6, 8, 12, 15].map((n) => <option key={n} value={n}>{n} packages</option>)}
      </select>
      {loading && <Loading />}
      {error && <ErrorBox message={error} />}
      {data && data.steps.length > 0 && <View key={`${count}`} data={data} />}
      {data && data.steps.length === 0 && <p className="text-sm text-muted">This scan has no packages to prioritize.</p>}
    </div>
  )
}
