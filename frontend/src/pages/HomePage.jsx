import RecentScans from '../components/RecentScans'
import ScanForm from '../components/ScanForm'
import StatusPanel from '../components/StatusPanel'

export default function HomePage() {
  return (
    <div className="mx-auto max-w-3xl space-y-6">
      <div>
        <h1 className="text-3xl font-bold tracking-tight">Dependency security, explained.</h1>
        <p className="mt-2 text-muted">
          Submit a public GitHub repository. DepGuard reads its package manifests and lockfiles
          (it never runs repository code) and maps every direct and transitive dependency.
        </p>
      </div>
      <ScanForm />
      <RecentScans />
      <StatusPanel />
    </div>
  )
}
