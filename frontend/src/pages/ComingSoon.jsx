import { Construction } from 'lucide-react'

// Navigation stub for pages built in a later phase. Shows NO fake data.
export default function ComingSoon({ title, phase, description }) {
  return (
    <div className="mx-auto max-w-2xl">
      <h1 className="mb-6 text-2xl font-bold tracking-tight">{title}</h1>
      <div className="card flex items-start gap-4">
        <Construction size={24} className="mt-0.5 shrink-0" />
        <div>
          <div className="font-semibold">Built in Phase {phase}</div>
          <p className="mt-1 text-sm text-muted">{description}</p>
        </div>
      </div>
    </div>
  )
}
