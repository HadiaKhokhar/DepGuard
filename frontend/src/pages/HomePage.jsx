import Logo from '../components/Logo'
import RecentScans from '../components/RecentScans'
import ScanForm from '../components/ScanForm'

export default function HomePage() {
  return (
    <div className="mx-auto flex max-w-3xl flex-col items-center gap-10 pt-6 md:pt-14">
      <Logo size={84} textClass="text-6xl md:text-7xl" accentWord />
      <ScanForm />
      <div className="w-full">
        <RecentScans />
      </div>
    </div>
  )
}
