import StatusPanel from '../components/StatusPanel'

export default function HomePage() {
  return (
    <div className="mx-auto max-w-3xl space-y-6">
      <div>
        <h1 className="text-3xl font-bold tracking-tight">Dependency security, explained.</h1>
        <p className="mt-2 text-muted">
          Submit a public GitHub repository and DepGuard maps its dependency graph and checks it for
          known vulnerabilities and supply-chain risk signals. The submission form arrives in Phase 2.
        </p>
      </div>
      <StatusPanel />
    </div>
  )
}
