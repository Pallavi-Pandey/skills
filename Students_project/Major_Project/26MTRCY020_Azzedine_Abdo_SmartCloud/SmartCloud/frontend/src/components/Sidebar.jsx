
import {
  LayoutDashboard,
  Network,
  Server,
  Scaling,
  Cloud,
  Activity,
  RefreshCw,
  Gauge,
  ChartNoAxesCombined,
  Wallet,
  Settings,
  CloudLightning,
  X,
} from 'lucide-react'

import { NavLink } from 'react-router-dom'

const navigation = [
  {
    title: 'OVERVIEW',
    items: [
      { label: 'Dashboard', path: '/', icon: LayoutDashboard },
    ],
  },
  {
    title: 'INFRASTRUCTURE',
    items: [
      { label: 'Load Balancer', path: '/load-balancer', icon: Network },
      { label: 'Server Instances', path: '/instances', icon: Server },
      { label: 'Auto Scaling', path: '/auto-scaling', icon: Scaling },
      { label: 'Cloud Bursting', path: '/cloud-bursting', icon: Cloud },
    ],
  },
  {
    title: 'OPERATIONS',
    items: [
      { label: 'Health Monitoring', path: '/health', icon: Activity },
      { label: 'Rolling Updates', path: '/rolling-updates', icon: RefreshCw },
      { label: 'Load Testing', path: '/load-testing', icon: Gauge },
    ],
  },
  {
    title: 'MANAGEMENT',
    items: [
      { label: 'Analytics', path: '/analytics', icon: ChartNoAxesCombined },
      { label: 'Cost Management', path: '/cost', icon: Wallet },
      { label: 'Settings', path: '/settings', icon: Settings },
    ],
  },
]

export default function Sidebar({ open, onClose }) {
  return (
    <>
      {open && (
        <button
          className="fixed inset-0 z-40 bg-black/60 lg:hidden"
          onClick={onClose}
          aria-label="Close navigation"
        />
      )}

      <aside
        className={`fixed inset-y-0 left-0 z-50 flex w-64 flex-col border-r border-white/10 bg-[#0d1423] transition-transform duration-300 lg:translate-x-0 ${
          open ? 'translate-x-0' : '-translate-x-full'
        }`}
      >
        <div className="flex h-20 items-center justify-between border-b border-white/10 px-6">
          <div className="flex items-center gap-3">
            <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-cyan-400/10 text-cyan-400">
              <CloudLightning size={23} />
            </div>
            <div>
              <h1 className="text-lg font-bold tracking-wide text-white">
                Smart<span className="text-cyan-400">Cloud</span>
              </h1>
              <p className="text-[10px] tracking-[2px] text-slate-500">
                CLOUD CONTROL CENTER
              </p>
            </div>
          </div>

          <button
            onClick={onClose}
            className="text-slate-400 hover:text-white lg:hidden"
            aria-label="Close sidebar"
          >
            <X size={20} />
          </button>
        </div>

        <nav className="flex-1 space-y-7 overflow-y-auto px-4 py-7">
          {navigation.map((section) => (
            <div key={section.title}>
              <p className="mb-3 px-3 text-[10px] font-bold tracking-[2px] text-slate-500">
                {section.title}
              </p>

              <div className="space-y-1">
                {section.items.map((item) => {
                  const Icon = item.icon

                  return (
                    <NavLink
                      key={item.path}
                      to={item.path}
                      end={item.path === '/'}
                      onClick={onClose}
                      className={({ isActive }) =>
                        `flex items-center gap-3 rounded-xl px-3 py-3 text-sm transition ${
                          isActive
                            ? 'bg-cyan-400/10 font-semibold text-cyan-300'
                            : 'text-slate-400 hover:bg-white/5 hover:text-white'
                        }`
                      }
                    >
                      <Icon size={18} />
                      <span>{item.label}</span>
                    </NavLink>
                  )
                })}
              </div>
            </div>
          ))}
        </nav>

        <div className="border-t border-white/10 p-4">
          <div className="rounded-xl border border-cyan-400/10 bg-cyan-400/5 p-3">
            <div className="mb-2 flex items-center gap-2 text-xs font-semibold text-cyan-300">
              <span className="h-2 w-2 rounded-full bg-emerald-400" />
              SYSTEM STATUS
            </div>
            <p className="text-xs text-slate-400">
              SmartCloud control center
            </p>
            <p className="mt-1 text-[10px] text-slate-500">
              Infrastructure workspace
            </p>
          </div>
        </div>
      </aside>
    </>
  )
}

