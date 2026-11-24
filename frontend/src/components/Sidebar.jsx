import { NavLink } from 'react-router-dom'
import { ShieldCheck } from 'lucide-react'
import { NAV_ITEMS } from './navItems'

export default function Sidebar() {
  return (
    <aside className="flex w-60 shrink-0 flex-col border-r border-gray-800 bg-black text-white">
      <div className="flex items-center gap-2 border-b border-gray-800 px-5 py-5">
        <ShieldCheck size={26} />
        <span className="text-lg font-bold tracking-tight">DepGuard</span>
      </div>
      <nav className="flex-1 space-y-1 p-3">
        {NAV_ITEMS.map(({ to, label, icon: Icon, end }) => (
          <NavLink
            key={to}
            to={to}
            end={end}
            className={({ isActive }) =>
              'flex items-center gap-3 rounded-md border-l-2 px-3 py-2 text-sm transition-colors ' +
              (isActive
                ? 'border-white bg-gray-800 font-semibold text-white'
                : 'border-transparent text-gray-400 hover:bg-gray-900 hover:text-white')
            }
          >
            <Icon size={18} />
            {label}
          </NavLink>
        ))}
      </nav>
      <div className="border-t border-gray-800 px-5 py-4 text-xs text-gray-500">
        Supply-chain risk analysis
      </div>
    </aside>
  )
}
