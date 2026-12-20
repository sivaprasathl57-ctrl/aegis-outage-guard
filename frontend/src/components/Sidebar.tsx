import React from 'react'
import {
  Activity,
  BarChart3,
  Cpu,
  FileSearch,
  Layers,
  Lock,
  Server,
  ShieldCheck,
  Zap,
} from 'lucide-react'
import { TabId } from '../types'

const ITEMS: Array<{ id: TabId; label: string; sub: string; icon: React.ComponentType<any> }> = [
  { id: 'overview', label: 'City Twin', sub: 'M1 Live Graph', icon: Activity },
  { id: 'services', label: 'Microservices', sub: 'Isolated Backends', icon: Server },
  { id: 'autosre', label: 'Cloud Scale SRE', sub: 'Auto-Heal · Shards', icon: Layers },
  { id: 'guard', label: 'Safe Change Guard', sub: 'M2 Canary 1%→100%', icon: ShieldCheck },
  { id: 'investigator', label: 'Investigator', sub: 'M3 Hero RCA', icon: FileSearch },
  { id: 'resilience', label: 'Resilience Lab', sub: 'M4·M5·M6·M7', icon: Zap },
  { id: 'scoreboard', label: 'Scoreboard', sub: 'Before vs After', icon: BarChart3 },
  { id: 'audit', label: 'Audit & RBAC', sub: 'Hash Chain', icon: Lock },
]

export const Sidebar: React.FC<{
  active: TabId
  onSelect: (t: TabId) => void
  onOpenChaos: () => void
  backendMode: 'live' | 'fallback'
}> = ({ active, onSelect, onOpenChaos, backendMode }) => (
  <aside className="w-64 shrink-0 border-r border-[#1b2944] bg-[#080f1d] flex flex-col">
    <div className="p-5 border-b border-[#1b2944]">
      <div className="flex items-center gap-2.5">
        <div className="h-9 w-9 rounded-xl bg-gradient-to-br from-sky-400 to-emerald-400 flex items-center justify-center text-slate-950 font-black">
          A
        </div>
        <div>
          <div className="font-bold tracking-tight text-base leading-none">AEGIS City</div>
          <div className="text-[11px] text-sky-400 mt-1">Outage-Proof Platform</div>
        </div>
      </div>
      <div className="mt-3 flex items-center gap-2 text-[11px]">
        <span
          className={`h-2 w-2 rounded-full ${
            backendMode === 'live' ? 'bg-emerald-400 animate-pulse' : 'bg-amber-400'
          }`}
        />
        <span className="text-slate-400">
          {backendMode === 'live' ? 'API Gateway Connected' : 'Offline Preview Mode'}
        </span>
      </div>
    </div>

    <nav className="p-3 space-y-1 flex-1">
      {ITEMS.map((item) => {
        const Icon = item.icon
        const isActive = active === item.id
        return (
          <button
            key={item.id}
            onClick={() => onSelect(item.id)}
            className={`w-full flex items-center gap-3 px-3 py-2.5 rounded-xl text-left transition ${
              isActive
                ? 'bg-sky-500/15 border border-sky-500/40 text-sky-200'
                : 'hover:bg-slate-800/60 border border-transparent text-slate-300'
            }`}
          >
            <Icon className={`w-4 h-4 ${isActive ? 'text-sky-400' : 'text-slate-400'}`} />
            <div>
              <div className="text-sm font-semibold leading-tight">{item.label}</div>
              <div className="text-[10px] text-slate-400">{item.sub}</div>
            </div>
          </button>
        )
      })}
    </nav>

    <div className="p-4 border-t border-[#1b2944] space-y-2">
      <button onClick={onOpenChaos} className="btn-danger w-full justify-center">
        <Cpu className="w-4 h-4" />
        Judge: Inject Fault
      </button>
      <div className="text-[10px] text-slate-500 text-center">
        All data synthetic · Safe simulation
      </div>
    </div>
  </aside>
)
