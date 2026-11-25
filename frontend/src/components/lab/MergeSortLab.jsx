import { useState } from 'react'
import StepControls from '../StepControls'
import { useRemote } from '../../hooks/useRemote'
import { useStepper } from '../../hooks/useStepper'
import { getMergeSort } from '../../services/api'
import { Chips, Complexity, ErrorBox, Loading, Stat, StepBox, TruncatedNote } from './ui'

function View({ data }) {
  const total = data.steps.length
  const stepper = useStepper(total)
  if (total === 0) return <p className="text-sm text-muted">Fewer than two items: nothing to sort.</p>
  const step = data.steps[stepper.index]
  const finished = stepper.index === stepper.last && !data.steps_truncated
  const log = data.steps.slice(0, stepper.index + 1)

  return (
    <div className="space-y-4">
      <section className="card space-y-2">
        <h3 className="text-sm font-semibold">Original collection (real packages from this scan)</h3>
        <Chips items={data.original} />
      </section>
      <StepControls stepper={stepper} total={total} />
      <StepBox>
        {step.op === 'split'
          ? `SPLIT (level ${step.depth}): cut the list of ${step.values.length} into two halves.`
          : `MERGE (level ${step.depth}): combine two sorted halves by repeatedly taking the smaller front item.`}
      </StepBox>

      <div className="grid gap-4 md:grid-cols-3">
        <section className="card space-y-2">
          <h3 className="text-sm font-semibold">Left</h3>
          <Chips items={step.left} />
        </section>
        <section className="card space-y-2">
          <h3 className="text-sm font-semibold">Right</h3>
          <Chips items={step.right} />
        </section>
        <section className="card space-y-2">
          <h3 className="text-sm font-semibold">{step.op === 'split' ? 'Before split' : 'Merged result'}</h3>
          <Chips items={step.op === 'split' ? step.values : step.result} />
        </section>
      </div>

      <section className="card space-y-2">
        <h3 className="text-sm font-semibold">Steps so far</h3>
        <ul className="max-h-48 space-y-1 overflow-y-auto font-mono text-xs">
          {log.map((s, i) => (
            <li key={i} style={{ paddingLeft: `${s.depth * 14}px` }} className={i === stepper.index ? 'font-bold' : 'text-muted'}>
              {s.op === 'split'
                ? `split ${s.values.length} → ${s.left.length} + ${s.right.length}`
                : `merge ${s.left.length} + ${s.right.length} → ${s.result.length}`}
            </li>
          ))}
        </ul>
      </section>
      <TruncatedNote show={data.steps_truncated} />

      <section className="card space-y-3">
        <h3 className="text-sm font-semibold">{finished ? 'Final sorted collection' : 'Final sorted collection (shown at the last step)'}</h3>
        {finished ? <Chips items={data.sorted} /> : <p className="text-sm text-muted">Play to the last step to reveal it.</p>}
        <div className="grid grid-cols-2 gap-4 sm:grid-cols-3">
          <Stat label="Items" value={data.complexity.n} />
          <Stat label="Comparisons" value={data.comparisons} />
          <Stat label="Order" value={data.reverse ? 'Descending' : 'Ascending'} />
        </div>
        <Complexity data={{ time: data.complexity.time, space: data.complexity.space }} />
      </section>
    </div>
  )
}

export default function MergeSortLab({ scanId }) {
  const [count, setCount] = useState(8)
  const [reverse, setReverse] = useState(false)
  const { loading, data, error } = useRemote(`ms|${scanId}|${count}|${reverse}`, () => getMergeSort(scanId, count, reverse))
  return (
    <div className="space-y-4">
      <div className="flex flex-wrap gap-3">
        <select className="input w-auto" value={count} onChange={(e) => setCount(Number(e.target.value))} aria-label="Number of packages">
          {[4, 6, 8, 12, 16].map((n) => <option key={n} value={n}>{n} packages</option>)}
        </select>
        <select className="input w-auto" value={String(reverse)} onChange={(e) => setReverse(e.target.value === 'true')} aria-label="Order">
          <option value="false">Ascending</option>
          <option value="true">Descending</option>
        </select>
      </div>
      {loading && <Loading />}
      {error && <ErrorBox message={error} />}
      {data && <View key={`${count}|${reverse}`} data={data} />}
    </div>
  )
}
