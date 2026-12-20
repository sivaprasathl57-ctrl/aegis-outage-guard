import React, { useEffect, useState } from 'react'
import { ExternalLink, FastForward, Play, RotateCcw, StepForward } from 'lucide-react'
import { api, STATUS_PAGE_URL } from './api'
import { AuditView } from './components/AuditView'
import { AutoSREView } from './components/AutoSREView'
import { ChaosDrawer } from './components/ChaosDrawer'
import { DependencyGraph } from './components/DependencyGraph'
import { ErrorBoundary } from './components/ErrorBoundary'
import { GuardView } from './components/GuardView'
import { InvestigatorView } from './components/InvestigatorView'
import { ResilienceView } from './components/ResilienceView'
import { ScoreboardView } from './components/ScoreboardView'
import { ServicesIsolationView } from './components/ServicesIsolationView'
import { Sidebar } from './components/Sidebar'
import { FALLBACK_EDGES, FALLBACK_NODES, FALLBACK_SIM_STATE } from './lib/fallbackDemo'
import { IncidentReport, SimState, TabId, TopologyEdge, TopologyNode } from './types'

const BEATS = [
  { id: 1, label: '1. Hook', tab: 'overview' as TabId },
  { id: 2, label: '2. WITHOUT AEGIS', tab: 'overview' as TabId },
  { id: 3, label: '3. WITH Guard (1%)', tab: 'guard' as TabId },
  { id: 4, label: '4. Investigator', tab: 'investigator' as TabId },
  { id: 5, label: '5. Resilience', tab: 'resilience' as TabId },
  { id: 6, label: '6. Scoreboard', tab: 'scoreboard' as TabId },
]

export function App() {
  const [tab, setTab] = useState<TabId>('overview')
  const [nodes, setNodes] = useState<TopologyNode[]>(FALLBACK_NODES)
  const [edges, setEdges] = useState<TopologyEdge[]>(FALLBACK_EDGES)
  const [sim, setSim] = useState<SimState>(FALLBACK_SIM_STATE)
  const [incident, setIncident] = useState<IncidentReport | null>(null)
  const [selectedNode, setSelectedNode] = useState<string | null>(null)
  const [chaosOpen, setChaosOpen] = useState(false)
  const [backendMode, setBackendMode] = useState<'live' | 'fallback'>('fallback')
  const [demoBeat, setDemoBeat] = useState(0)
  const [narrative, setNarrative] = useState(
    'Press "Run Demo" to step through the 5-minute winning showcase, or click Microservices to crash one backend independently.',
  )

  const refreshSim = async () => {
    try {
      const [topo, st] = await Promise.all([api.topology(), api.simState()])
      setNodes(topo.nodes)
      setEdges(topo.edges)
      setSim(st)
      setBackendMode('live')
    } catch {
      setBackendMode('fallback')
    }
  }

  useEffect(() => {
    refreshSim()
  }, [])

  const runBeat = async (beatId: number) => {
    const info = BEATS.find((b) => b.id === beatId)
    setDemoBeat(beatId)
    if (info) setTab(info.tab)
    try {
      const res = await api.demoStep(beatId)
      setNarrative(res.narrative || '')
      await refreshSim()
      if (beatId === 4) {
        const list = await api.incidents()
        if (list.incidents?.[0]) setIncident(list.incidents[0])
      }
    } catch {
      setNarrative(`Offline preview: Beat ${beatId} selected. Start the backend services to run live telemetry.`)
    }
  }

  const handleInject = async (nodeId: string, faultType: string, severity: number) => {
    await api.injectFault(nodeId, faultType, severity)
    await refreshSim()
    setTab('overview')
  }

  const selectedMeta = nodes.find((n) => n.id === selectedNode)
  const selectedSt = selectedNode ? sim.nodes[selectedNode] : null

  return (
    <ErrorBoundary>
      <div className="min-h-screen flex bg-[#060b16] text-slate-100">
        <Sidebar active={tab} onSelect={setTab} onOpenChaos={() => setChaosOpen(true)} backendMode={backendMode} />

        <main className="flex-1 min-w-0 p-5 md:p-7 space-y-5 overflow-y-auto">
          {/* Demo Choreography Top Strip */}
          <header className="panel p-4 flex flex-col gap-3">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div>
                <div className="text-[11px] font-bold tracking-wider text-sky-400 uppercase">5-Minute Winning Demo Controller</div>
                <p className="text-sm text-slate-200 mt-0.5">{narrative}</p>
              </div>
              <div className="flex items-center gap-2 shrink-0">
                <a href={STATUS_PAGE_URL} target="_blank" rel="noreferrer" className="btn-ghost text-xs">
                  OOB Status Page <ExternalLink className="w-3.5 h-3.5" />
                </a>
                <button onClick={() => runBeat(demoBeat >= 6 ? 1 : demoBeat + 1)} className="btn-primary">
                  <Play className="w-4 h-4" />
                  {demoBeat === 0 ? 'Run Demo' : demoBeat >= 6 ? 'Restart Demo' : `Next: Beat ${demoBeat + 1}`}
                </button>
              </div>
            </div>
            <div className="flex flex-wrap gap-1.5">
              {BEATS.map((b) => (
                <button
                  key={b.id}
                  onClick={() => runBeat(b.id)}
                  className={`text-xs px-3 py-1 rounded-full border transition ${
                    demoBeat === b.id
                      ? 'bg-sky-500 text-slate-950 font-bold border-sky-400'
                      : 'bg-slate-900/70 text-slate-300 border-slate-700 hover:border-sky-500/50'
                  }`}
                >
                  {b.label}
                </button>
              ))}
            </div>
          </header>

          {tab === 'overview' && (
            <div className="space-y-4">
              <div className="grid grid-cols-2 lg:grid-cols-5 gap-3">
                <div className="panel p-4"><div className="text-xs text-slate-400">Avg City Health</div><div className={`text-2xl font-black mt-1 ${sim.impact.avg_health < 70 ? 'text-rose-400' : 'text-emerald-400'}`}>{sim.impact.avg_health}%</div></div>
                <div className="panel p-4"><div className="text-xs text-slate-400">Blast Radius</div><div className={`text-2xl font-black mt-1 ${sim.impact.blast_radius_pct > 25 ? 'text-rose-400' : 'text-sky-400'}`}>{sim.impact.blast_radius_pct}%</div></div>
                <div className="panel p-4"><div className="text-xs text-slate-400">Active Alerts</div><div className="text-2xl font-black mt-1 text-amber-300">{sim.alert_count}</div></div>
                <div className="panel p-4"><div className="text-xs text-slate-400">Critical Up (911/Hosp)</div><div className="text-2xl font-black mt-1 text-emerald-300">{sim.impact.critical_services_up}/{sim.impact.critical_services_total}</div></div>
                <div className="panel p-4"><div className="text-xs text-slate-400">Sim Clock</div><div className="text-2xl font-black mt-1 font-mono">{sim.sim_time_sec}s</div></div>
              </div>

              <div className="panel p-4 space-y-3">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div>
                    <h2 className="font-bold text-base">{sim.active_scenario_title}</h2>
                    {sim.inspired_by && <p className="text-[11px] text-slate-400">{sim.inspired_by}</p>}
                  </div>
                  <div className="flex gap-2">
                    <button onClick={async () => { await api.clock('step', 1); refreshSim() }} className="btn-ghost text-xs py-1"><StepForward className="w-3.5 h-3.5" />Step</button>
                    <button onClick={async () => { await api.clock('fast_forward', 6); refreshSim() }} className="btn-ghost text-xs py-1"><FastForward className="w-3.5 h-3.5" />Fast-Forward</button>
                    <button onClick={async () => { await api.resetSim(); refreshSim() }} className="btn-ghost text-xs py-1"><RotateCcw className="w-3.5 h-3.5" />Reset</button>
                  </div>
                </div>

                <DependencyGraph
                  nodes={nodes}
                  edges={edges}
                  states={sim.nodes}
                  cascadeEdges={incident?.cascade_edges}
                  selectedNodeId={selectedNode}
                  onSelectNode={setSelectedNode}
                />

                {selectedMeta && selectedSt && (
                  <div className="p-3 rounded-xl bg-slate-900/90 border border-sky-500/35 flex flex-wrap justify-between gap-3 text-xs">
                    <div>
                      <strong className="text-sky-300">{selectedMeta.name}</strong> ({selectedMeta.layer} · {selectedMeta.district} · {selectedMeta.fault_domain})
                      <div className="text-slate-400 mt-0.5">{selectedMeta.description}</div>
                    </div>
                    <div className="font-mono flex gap-4 items-center">
                      <span>Health: <strong>{selectedSt.health.toFixed(1)}%</strong></span>
                      <span>Latency: <strong>{selectedSt.latency_ms.toFixed(0)}ms</strong></span>
                      <span>Error: <strong>{(selectedSt.error_rate * 100).toFixed(2)}%</strong></span>
                    </div>
                  </div>
                )}
              </div>
            </div>
          )}

          {tab === 'services' && <ServicesIsolationView />}
          {tab === 'autosre' && <AutoSREView />}
          {tab === 'guard' && <GuardView onChange={refreshSim} />}
          {tab === 'investigator' && <InvestigatorView incident={incident} onInvestigated={setIncident} />}
          {tab === 'resilience' && <ResilienceView />}
          {tab === 'scoreboard' && <ScoreboardView />}
          {tab === 'audit' && <AuditView />}
        </main>

        <ChaosDrawer open={chaosOpen} nodes={nodes} onClose={() => setChaosOpen(false)} onInject={handleInject} />
      </div>
    </ErrorBoundary>
  )
}

export default App
