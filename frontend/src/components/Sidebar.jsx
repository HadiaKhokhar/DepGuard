import { Link, useLocation } from 'react-router-dom'
import { ShieldCheck } from 'lucide-react'
import { NAV_ITEMS, isNavActive } from './navItems'

export default function Sidebar() {
  const { pathname } = useLocation()
  return (
    <aside className="flex w-60 shrink-0 flex-col border-r border-gray-800 bg-black text-white">
      <div className="flex items-center gap-2 border-b border-gray-800 px-5 py-5">
        <ShieldCheck size={26} />
        <span className="text-lg font-bold tracking-tight">DepGuard</span>
      </div>
      <nav className="flex-1 space-y-1 p-3" aria-label="Main">
        {NAV_ITEMS.map((item) => {
          const Icon = item.icon
          const active = isNavActive(item, pathname)
          return (
            <Link
              key={item.to}
              to={item.to}
              aria-current={active ? 'page' : undefined}
              className={
                'flex items-center gap-3 rounded-md border-l-2 px-3 py-2 text-sm transition-colors ' +
                (active
                  ? 'border-white bg-gray-800 font-semibold text-white'
                  : 'border-transparent text-gray-400 hover:bg-gray-900 hover:text-white')
              }
            >
              <Icon size={18} />
              {item.label}
            </Link>
          )
        })}
      </nav>
      <div className="border-t border-gray-800 px-5 py-4 text-xs text-gray-500">
        Supply-chain risk analysis
      </div>
    </aside>
  )
}
