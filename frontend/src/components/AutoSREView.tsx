import React, { useEffect, useState } from 'react'
import { AlertTriangle, CheckCircle2, Layers, RefreshCw, Shield, Zap } from 'lucide-react'
import { api } from '../api'

export const AutoSREView: React.FC = () => {
  const [state, setState] = useState<any>(null)
  const [msg, setMsg] = useState<string | null>(null)
  const [poisonTenant, setPoisonTenant] = useState<string>('')

  const refresh = async () => {
    try {
      setState(await api.autosreState())
    } catch {
      setState({
        patterns: [
          { id: 'metastable-retry-storm', title: 'Metastable Retry Storm (Queue Death Spiral)', category: 'Amplification', symptom: 'Retries pin queues at 100% even after origin recovers.', auto_fix: 'trip_retry_breaker', manual_mttr_min: 140, aegis_mttr_sec: 8 },
          { id: 'az-partition-gray-failure', title: 'Availability Zone Gray Failure', category: 'Infrastructure', symptom: '18% partial packet loss fools binary ping health checks.', auto_fix: 'evacuate_az', manual_mttr_min: 185, aegis_mttr_sec: 6 },
          { id: 'poison-pill-noisy-neighbor', title: 'Poison-Pill Request / Noisy Neighbor', category: 'Multi-Tenancy', symptom: 'One tenant poisons shared workers; shuffle sharding isolates it.', auto_fix: 'shuffle_shard_isolate', manual_mttr_min: 95, aegis_mttr_sec: 4 },
          { id: 'control-plane-deadlock', title: 'Control-Plane / Data-Plane Deadlock', category: 'Architecture', symptom: 'Control plane depends on failing data plane during cold recovery.', auto_fix: 'activate_static_stability', manual_mttr_min: 310, aegis_mttr_sec: 12 },
        ],
        az_status: [
          { az: 'fd-west-1', region: 'west', traffic_pct: 34, packet_loss_pct: 0.08, p99_ms: 22, status: 'healthy', evacuated: false },
          { az: 'fd-central-1', region: 'central', traffic_pct: 33, packet_loss_pct: 0.05, p99_ms: 19, status: 'healthy', evacuated: false },
          { az: 'fd-east-1', region: 'east', traffic_pct: 33, packet_loss_pct: 0.06, p99_ms: 20, status: 'healthy', evacuated: false },
        ],
        gray_failures: [],
        retry_breaker: { incoming_rps: 1040, retry_amplification: 1.04, queue_depth_pct: 18, metastable_risk: 'low', breaker_mode: 'adaptive_normal', jitter_backoff_active: false },
        shuffle_sharding: { workers: 8, shard_size: 2, unique_cells: 28, blast_radius_without_sharding_pct: 0, blast_radius_with_sharding_pct: 0, customers_protected_pct: 100, assignments: {} },
        remediation_log: [],
      })
    }
  }

  useEffect(() => {
    refresh()
  }, [])

  const trigger = async (patternId: string) => {
    setMsg(null)
    const next = await api.autosreTrigger(patternId)
    setState(next)
    if (patternId === 'poison-pill-noisy-neighbor') setPoisonTenant('tenant-03')
  }

  const remediate = async (action: string, target = 'fd-west-1') => {
    const res = await api.autosreRemediate(action, target)
    setMsg(res.detail)
    setState(res.state)
  }

  const simulateShard = async (tenant: string) => {
    setPoisonTenant(tenant)
    try {
      const shard = await api.autosreShuffleShard(tenant || undefined)
      setState((prev: any) => ({ ...prev, shuffle_sharding: shard }))
    } catch {
      // ignore offline
    }
  }

  const shard = state?.shuffle_sharding || {}
  const retry = state?.retry_breaker || {}
  return (
    <div className="space-y-5">
      <div className="panel p-5 flex flex-wrap items-center justify-between gap-4">
        <div>
          <h2 className="text-xl font-bold flex items-center gap-2">
            <Layers className="w-5 h-5 text-sky-400" />
            Cloud-Scale Auto-SRE Engine
            <span className="text-xs px-2 py-0.5 rounded-full bg-emerald-500/20 text-emerald-300 font-mono">
              autosre-service:8007
            </span>
          </h2>
          <p className="text-sm text-slate-400 mt-1">
            Hyperscaler resilience primitives modeled on AWS Builders&apos; Library patterns: <strong>Shuffle Sharding</strong>, <strong>Metastable Retry Breaker</strong>, <strong>Gray-Failure Detector</strong>, and <strong>AZ Evacuation (Static Stability)</strong>.
          </p>
        </div>
        <button onClick={async () => { setState(await api.autosreReset()); setPoisonTenant(''); setMsg(null) }} className="btn-ghost text-xs">
          <RefreshCw className="w-3.5 h-3.5" /> Reset Lab
        </button>
      </div>

      {msg && (
        <div className="p-3.5 rounded-xl bg-emerald-500/15 border border-emerald-500/45 text-sm text-emerald-200 flex items-center gap-2">
          <CheckCircle2 className="w-4 h-4 shrink-0" />
          <span><strong>AUTO-HEALED:</strong> {msg}</span>
        </div>
      )}

      {/* Gray Failures Banner */}
      {(state?.gray_failures || []).length > 0 && (
        <div className="p-4 rounded-xl bg-rose-500/15 border border-rose-500/50 flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-start gap-2 text-sm text-rose-200">
            <AlertTriangle className="w-5 h-5 shrink-0 mt-0.5" />
            <div>
              <strong>GRAY FAILURE DETECTED on {state.gray_failures[0].az}!</strong> Ping health check reports <code>PASS (MISLEADING)</code>, but packet loss is <strong>{state.gray_failures[0].packet_loss_pct}%</strong> (p99 = {state.gray_failures[0].p99_ms}ms).
            </div>
          </div>
          <button onClick={() => remediate('evacuate_az', state.gray_failures[0].az)} className="btn-primary text-xs">
            <Zap className="w-3.5 h-3.5" /> Evacuate AZ Now (6s)
          </button>
        </div>
      )}

      {/* AZ Traffic & Retry Storm Row */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        <div className="panel p-5 space-y-3">
          <h3 className="font-semibold text-sm flex items-center gap-2">
            <Shield className="w-4 h-4 text-sky-400" />
            Availability Zone Static Stability &amp; Evacuation
          </h3>
          <div className="space-y-2">
            {(state?.az_status || []).map((az: any) => (
              <div key={az.az} className="p-3 rounded-xl bg-slate-900/80 border border-slate-800 flex items-center justify-between gap-2 text-xs">
                <div>
                  <strong className="font-mono">{az.az}</strong>
                  <span className="text-slate-400 ml-2">loss={az.packet_loss_pct}% · p99={az.p99_ms}ms</span>
                </div>
                <div className="flex items-center gap-2">
                  <span className={`font-mono font-bold ${az.evacuated ? 'text-sky-300' : az.status === 'gray_failure' ? 'text-rose-400' : 'text-emerald-400'}`}>
                    {az.traffic_pct}% traffic
                  </span>
                  {!az.evacuated && (
                    <button onClick={() => remediate('evacuate_az', az.az)} className="btn-ghost text-[11px] py-1 px-2">
                      Evacuate
                    </button>
                  )}
                </div>
              </div>
            ))}
          </div>
        </div>

        <div className="panel p-5 space-y-3">
          <div className="flex items-center justify-between gap-2">
            <h3 className="font-semibold text-sm flex items-center gap-2">
              <Zap className="w-4 h-4 text-amber-400" />
              Metastable Retry-Storm Breaker
            </h3>
            <span className={`text-[11px] font-bold px-2 py-0.5 rounded-full ${
              retry.metastable_risk === 'critical' ? 'bg-rose-500/20 text-rose-300' : 'bg-emerald-500/20 text-emerald-300'
            }`}>
              RISK: {(retry.metastable_risk || 'low').toUpperCase()}
            </span>
          </div>
          <div className="grid grid-cols-3 gap-2 text-center text-xs">
            <div className="p-2.5 rounded-lg bg-slate-900"><div className="text-slate-400">Retry Amp</div><div className={`text-lg font-black ${retry.retry_amplification > 2 ? 'text-rose-400' : 'text-emerald-400'}`}>{retry.retry_amplification}x</div></div>
            <div className="p-2.5 rounded-lg bg-slate-900"><div className="text-slate-400">Queue Depth</div><div className={`text-lg font-black ${retry.queue_depth_pct > 75 ? 'text-rose-400' : 'text-sky-300'}`}>{retry.queue_depth_pct}%</div></div>
            <div className="p-2.5 rounded-lg bg-slate-900"><div className="text-slate-400">Incoming RPS</div><div className="text-lg font-black text-slate-200">{retry.incoming_rps}</div></div>
          </div>
          <button onClick={() => remediate('trip_retry_breaker', 'global-queue')} className="btn-ok w-full justify-center text-xs">
            Trip Adaptive Retry Breaker + Full-Jitter Backoff (8s Recovery)
          </button>
        </div>
      </div>

      {/* Shuffle Sharding Isolation Proof */}
      <div className="panel p-5 space-y-3">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div>
            <h3 className="font-semibold text-sm">Shuffle Sharding Blast-Radius Containment</h3>
            <p className="text-xs text-slate-400">
              {shard.workers || 8} workers · {shard.shard_size || 2} workers/tenant → <strong>{shard.unique_cells || 28} unique isolated cells</strong>. Poison one tenant and watch unrelated customers stay protected!
            </p>
          </div>
          <div className="flex gap-2">
            <button onClick={() => simulateShard('tenant-03')} className="btn-danger text-xs py-1">Poison tenant-03</button>
            <button onClick={() => simulateShard('')} className="btn-ghost text-xs py-1">Clear</button>
          </div>
        </div>
        <div className="grid grid-cols-1 sm:grid-cols-3 gap-3 text-center text-xs">
          <div className="p-3 rounded-xl bg-rose-500/10 border border-rose-500/30">
            <div className="text-slate-400">Blast Radius WITHOUT Sharding</div>
            <div className="text-2xl font-black text-rose-400">{shard.blast_radius_without_sharding_pct ?? 0}%</div>
          </div>
          <div className="p-3 rounded-xl bg-emerald-500/10 border border-emerald-500/35">
            <div className="text-slate-400">Blast Radius WITH Shuffle Sharding</div>
            <div className="text-2xl font-black text-emerald-400">{shard.blast_radius_with_sharding_pct ?? 0}%</div>
          </div>
          <div className="p-3 rounded-xl bg-sky-500/10 border border-sky-500/35">
            <div className="text-slate-400">Customers Protected</div>
            <div className="text-2xl font-black text-sky-300">{shard.customers_protected_pct ?? 100}%</div>
          </div>
        </div>
        {poisonTenant && (
          <div className="text-xs text-slate-300">
            Poisoned <code>{poisonTenant}</code> hit workers <code>{(shard.poisoned_workers || []).join(', ')}</code>.
            Completely unaffected tenants: <strong>{(shard.unaffected_tenants || []).length}</strong> / 20.
          </div>
        )}
      </div>

      {/* Hyperscaler Outage Playbook */}
      <div className="panel p-5 space-y-3">
        <h3 className="font-semibold text-sm">Cloud-Scale Outage Playbook (One-Click Inject → Auto-Heal in Seconds)</h3>
        <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-3">
          {(state?.patterns || []).map((p: any) => {
            const active = state?.active_pattern_id === p.id
            return (
              <div key={p.id} className={`p-4 rounded-xl border flex flex-col justify-between gap-3 ${active ? 'bg-rose-950/25 border-rose-500/60' : 'bg-slate-900/70 border-slate-800'}`}>
                <div className="space-y-1">
                  <div className="text-[10px] font-bold uppercase text-sky-400">{p.category}</div>
                  <div className="text-sm font-bold">{p.title}</div>
                  <p className="text-xs text-slate-400">{p.symptom}</p>
                  <div className="text-[11px] font-mono text-emerald-300 pt-1">
                    Manual: {p.manual_mttr_min}m → AEGIS Auto-Heal: {p.aegis_mttr_sec}s
                  </div>
                </div>
                <div className="flex gap-2">
                  <button onClick={() => trigger(p.id)} className="btn-danger text-xs flex-1 justify-center py-1.5">Simulate</button>
                  <button onClick={() => remediate(p.auto_fix, p.blast_domain)} className="btn-ok text-xs flex-1 justify-center py-1.5">Auto-Heal</button>
                </div>
              </div>
            )
          })}
        </div>
      </div>

      {(state?.remediation_log || []).length > 0 && (
        <div className="panel p-4 space-y-2">
          <h3 className="text-xs font-bold uppercase text-slate-400">Closed-Loop Self-Healing Log</h3>
          <div className="space-y-1.5 max-h-40 overflow-y-auto text-xs">
            {state.remediation_log.map((l: any) => (
              <div key={l.id} className="p-2 rounded bg-slate-900/80 border border-slate-800">
                <span className={`font-mono font-bold mr-2 ${l.status === 'healed' ? 'text-emerald-400' : 'text-amber-300'}`}>[{l.event}]</span>
                {l.detail}
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  )
}
