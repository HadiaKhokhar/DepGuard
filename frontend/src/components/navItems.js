import {
  Activity, FileText, FlaskConical, History, Home, LayoutDashboard, Network, Package, ShieldAlert,
} from 'lucide-react'

export const NAV_ITEMS = [
  { to: '/', label: 'Home', icon: Home },
  { to: '/dashboard', label: 'Dashboard', icon: LayoutDashboard, segment: 'dashboard' },
  { to: '/inventory', label: 'Dependencies', icon: Package, segment: 'inventory' },
  { to: '/findings', label: 'Findings', icon: ShieldAlert, segment: 'findings' },
  { to: '/graph', label: 'Dependency Graph', icon: Network, segment: 'graph' },
  { to: '/algorithms', label: 'Algorithm Lab', icon: FlaskConical, segment: 'algorithms' },
  { to: '/history', label: 'Scan History', icon: History },
  { to: '/reports', label: 'Reports', icon: FileText, segment: 'reports' },
  { to: '/system', label: 'System Check', icon: Activity },
]

// A link is active on its own URL AND on the per-scan URL it redirects to.
export function isNavActive(item, pathname) {
  if (item.to === '/') return pathname === '/' || /^\/scans\/\d+\/?$/.test(pathname)
  if (!item.segment) return pathname === item.to
  return pathname === item.to || new RegExp(`^/scans/\\d+/${item.segment}/?$`).test(pathname)
}
