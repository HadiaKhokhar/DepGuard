import { ChevronLeft, ChevronRight, ChevronsLeft, ChevronsRight, Pause, Play } from 'lucide-react'

export default function StepControls({ stepper, total }) {
  const { index, last, running, delay, setDelay, go, toggle } = stepper
  return (
    <div className="flex flex-wrap items-center gap-2">
      <button className="btn-secondary" onClick={() => go(0)} aria-label="First step"><ChevronsLeft size={16} /></button>
      <button className="btn-secondary" onClick={() => go(index - 1)} aria-label="Previous step"><ChevronLeft size={16} /></button>
      <button className="btn-primary" onClick={toggle} aria-label={running ? 'Pause' : 'Play'}>
        {running ? <Pause size={16} /> : <Play size={16} />}
        {running ? 'Pause' : 'Play'}
      </button>
      <button className="btn-secondary" onClick={() => go(index + 1)} aria-label="Next step"><ChevronRight size={16} /></button>
      <button className="btn-secondary" onClick={() => go(last)} aria-label="Last step"><ChevronsRight size={16} /></button>
      <input
        type="range" min={0} max={last} value={index}
        onChange={(e) => go(Number(e.target.value))}
        className="min-w-32 flex-1 accent-ink" aria-label="Step position"
      />
      <span className="text-sm tabular-nums text-muted">Step {total === 0 ? 0 : index + 1} / {total}</span>
      <select className="input w-auto" value={delay} onChange={(e) => setDelay(Number(e.target.value))} aria-label="Speed">
        <option value={1200}>Slow</option>
        <option value={700}>Normal</option>
        <option value={250}>Fast</option>
      </select>
    </div>
  )
}
