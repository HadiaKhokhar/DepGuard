import StatusPanel from '../components/StatusPanel'

export default function SystemPage() {
  return (
    <div className="mx-auto max-w-3xl space-y-5">
      <div>
        <h1 className="text-2xl font-bold tracking-tight">System check</h1>
        <p className="mt-1 text-sm text-muted">
          Checks that the frontend, the backend API and the database are working. The backend row calls
          /api/health; the database row runs a real query through the backend.
        </p>
      </div>
      <StatusPanel />
    </div>
  )
}
