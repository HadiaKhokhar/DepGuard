import { useState } from 'react'
import StepControls from '../StepControls'
import { useRemote } from '../../hooks/useRemote'
import { useStepper } from '../../hooks/useStepper'
import { getBinarySearch } from '../../services/api'
import { Chips, Complexity, ErrorBox, Loading, Stat, StepBox, TargetForm } from './ui'

function describe(s) {
  if (s.op === 'not_found') return `The range is empty (low ${s.low} > high ${s.high}). "${s.target}" is not in the index.`
  if (s.result === 'found') return `Middle index ${s.mid} holds "${s.value}", which equals the target. FOUND.`
  if (s.result === 'go_right') return `Middle index ${s.mid} holds "${s.value}", which sorts BEFORE the target. Search the right half.`
  return `Middle index ${s.mid} holds "${s.value}", which sorts AFTER the target. Search the left half.`
}

function View({ data }) {
  const total = data.steps.length
  const stepper = useStepper(total)
  const step = data.steps[stepper.index]
  const size = data.index_size
  const left = Math.min(100, (step.low / size) * 100)
  const width = Math.max(0, Math.min(100 - left, ((step.high - step.low + 1) / size) * 100))
  const probes = data.steps.slice(0, stepper.index + 1)

  return (
    <div className="space-y-4">
      <StepControls stepper={stepper} total={total} />
      <StepBox>{describe(step)}</StepBox>

      <section className="card space-y-3">
        <div className="grid grid-cols-2 gap-4 sm:grid-cols-4">
          <Stat label="Target" value={<span className="break-all font-mono text-sm">{data.target}</span>} />
          <Stat label="Low" value={step.low} />
          <Stat label="Mid" value={step.mid ?? '-'} />
          <Stat label="High" value={step.high} />
        </div>
        <div>
          <div className="mb-1 text-xs text-muted">Sorted index of {size} packages. Shaded = remaining search range, bar = middle probe.</div>
          <div className="relative h-7 overflow-hidden rounded border border-line bg-page">
            <div className="absolute top-0 h-full bg-gray-300 dark:bg-gray-700" style={{ left: `${left}%`, width: `${width}%` }} />
            {step.mid !== undefined && (
              <div className="absolute top-0 h-full w-0.5 bg-ink" style={{ left: `${((step.mid + 0.5) / size) * 100}%` }} />
            )}
          </div>
        </div>
      </section>

      <section className="card space-y-2">
        <h3 className="text-sm font-semibold">Probes so far</h3>
        <table className="w-full text-left font-mono text-xs">
          <thead className="text-muted"><tr><th className="py-1">#</th><th>low</th><th>mid</th><th>high</th><th>value at mid</th><th>decision</th></tr></thead>
          <tbody>
            {probes.map((p, i) => (
              <tr key={i} className={i === stepper.index ? 'font-bold' : 'text-muted'}>
                <td className="py-0.5">{i + 1}</td><td>{p.low}</td><td>{p.mid ?? '-'}</td><td>{p.high}</td>
                <td className="max-w-48 truncate">{p.value ?? '-'}</td><td>{p.result ?? 'not found'}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </section>

      <section className="card space-y-3">
        <h3 className="text-sm font-semibold">Full run result</h3>
        <div className="grid grid-cols-2 gap-4 sm:grid-cols-4">
          <Stat label="Found" value={data.found ? `Yes (index ${data.index})` : 'No'} />
          <Stat label="Binary comparisons" value={data.comparisons} />
          <Stat label="Linear search would need" value={data.linear_search_comparisons} />
          <Stat label="Index size (n)" value={size} />
        </div>
        <Complexity data={{ time: data.complexity.time, space: data.complexity.space }} />
        <div>
          <div className="mb-1 text-sm font-medium">First entries of the index (sorted with our merge sort)</div>
          <Chips items={data.sorted_index_preview} max={25} />
        </div>
      </section>
    </div>
  )
}

export default function BinarySearchLab({ scanId }) {
  const [target, setTarget] = useState('')
  const { loading, data, error } = useRemote(`bs|${scanId}|${target}`, () => getBinarySearch(scanId, target))
  return (
    <div className="space-y-4">
      <TargetForm placeholder="Package key to find, e.g. react@18.2.0 (empty = pick one from the index)" onApply={setTarget} />
      {loading && <Loading />}
      {error && <ErrorBox message={error} />}
      {data && data.steps.length > 0 && <View key={target} data={data} />}
      {data && data.steps.length === 0 && <p className="text-sm text-muted">{data.note || 'Nothing to search.'}</p>}
    </div>
  )
}
