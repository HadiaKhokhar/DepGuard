import {
  FileText, FlaskConical, History, Home, LayoutDashboard, Network, Package, ShieldAlert,
} from 'lucide-react'

export const NAV_ITEMS = [
  { to: '/', label: 'Home', icon: Home, end: true },
  { to: '/dashboard', label: 'Dashboard', icon: LayoutDashboard },
  { to: '/inventory', label: 'Dependencies', icon: Package },
  { to: '/findings', label: 'Findings', icon: ShieldAlert },
  { to: '/graph', label: 'Dependency Graph', icon: Network },
  { to: '/algorithms', label: 'Algorithm Lab', icon: FlaskConical },
  { to: '/history', label: 'Scan History', icon: History },
  { to: '/reports', label: 'Reports', icon: FileText },
]
