import React, { useEffect, useState } from 'react'
import { CheckCircle2, Power, RefreshCw, Search, ShieldAlert, UserCheck, XCircle } from 'lucide-react'
import { api } from '../api'
import { ServiceStatusItem } from '../types'

export const ServicesIsolationView: React.FC = () => {
  const [services, setServices] = useState<ServiceStatusItem[]>([])
  const [healthyCount, setHealthyCount] = useState(0)
  const [loading, setLoading] = useState(false)
  const [searchQ, setSearchQ] = useState('storage')
  const [searchOut, setSearchOut] = useState<any>(null)
  const [searchErr, setSearchErr] = useState<string | null>(null)
  const [loginOut, setLoginOut] = useState<any>(null)
  const [loginErr, setLoginErr] = useState<string | null>(null)

  const refresh = async () => {
    setLoading(true)
    try {
      const data = await api.servicesStatus()
      setServices(data.services || [])
      setHealthyCount(data.healthy_services || 0)
    } catch {
      setServices([
        { name: 'auth-service', port: 8001, url: 'http://localhost:8001', role: 'Login, RBAC, M5 Session Auth, M6 SD-JWT VC', status: 'healthy', latency_ms: 4.1, breaker: { service: 'auth-service', breaker_state: 'CLOSED', consecutive_failures: 0, total_requests: 12, total_failures: 0 } },
        { name: 'search-service', port: 8002, url: 'http://localhost:8002', role: 'Independent Search & Indexing Backend', status: 'healthy', latency_ms: 3.4, breaker: { service: 'search-service', breaker_state: 'CLOSED', consecutive_failures: 0, total_requests: 9, total_failures: 0 } },
        { name: 'simulator-service', port: 8003, url: 'http://localhost:8003', role: 'M1 City Simulator + Chaos Lab', status: 'healthy', latency_ms: 6.2, breaker: { service: 'simulator-service', breaker_state: 'CLOSED', consecutive_failures: 0, total_requests: 25, total_failures: 0 } },
        { name: 'guard-service', port: 8004, url: 'http://localhost:8004', role: 'M2 Safe Change Guard', status: 'healthy', latency_ms: 5.0, breaker: { service: 'guard-service', breaker_state: 'CLOSED', consecutive_failures: 0, total_requests: 8, total_failures: 0 } },
        { name: 'investigator-service', port: 8005, url: 'http://localhost:8005', role: 'M3 Outage Investigator (Hero RCA Engine)', status: 'healthy', latency_ms: 11.4, breaker: { service: 'investigator-service', breaker_state: 'CLOSED', consecutive_failures: 0, total_requests: 6, total_failures: 0 } },
        { name: 'resilience-service', port: 8006, url: 'http://localhost:8006', role: 'M4 Microgrid Load-Shedding + M7 Deepfake Tracker', status: 'healthy', latency_ms: 7.8, breaker: { service: 'resilience-service', breaker_state: 'CLOSED', consecutive_failures: 0, total_requests: 5, total_failures: 0 } },
        { name: 'autosre-service', port: 8007, url: 'http://localhost:8007', role: 'AWS-Scale Auto-SRE (Shuffle Sharding, Metastable Breaker, AZ Evacuation)', status: 'healthy', latency_ms: 4.9, breaker: { service: 'autosre-service', breaker_state: 'CLOSED', consecutive_failures: 0, total_requests: 7, total_failures: 0 } },
      ])
      setHealthyCount(7)
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    refresh()
    const id = setInterval(refresh, 5000)
    return () => clearInterval(id)
  }, [])

  const toggle = async (svc: ServiceStatusItem) => {
    const action = svc.status === 'healthy' ? 'fail' : 'recover'
    try {
      await api.serviceChaos(svc.name, action)
    } catch {
      // ignore if offline preview
    }
    await refresh()
  }

  const testSearch = async () => {
    setSearchErr(null)
    setSearchOut(null)
    try {
      setSearchOut(await api.search(searchQ))
    } catch (e: any) {
      setSearchErr(e.message || 'Search backend isolated failure')
    }
  }

  const testLogin = async () => {
    setLoginErr(null)
    setLoginOut(null)
    try {
      setLoginOut(await api.login('approver'))
    } catch (e: any) {
      setLoginErr(e.message || 'Auth backend isolated failure')
    }
  }

  return (
    <div className="space-y-5">
      <div className="panel p-5 flex flex-wrap items-center justify-between gap-4">
        <div>
          <h2 className="text-xl font-bold flex items-center gap-2">
            Isolated Microservices Architecture
            <span className="text-xs px-2.5 py-0.5 rounded-full bg-sky-500/20 text-sky-300 border border-sky-500/40">
              {healthyCount}/{services.length} Healthy
            </span>
          </h2>
          <p className="text-sm text-slate-400 mt-1">
            Each function runs in its <strong>own separate backend process &amp; port</strong> behind the API Gateway circuit breaker.
            Crash <code>search-service</code> and watch <code>auth-service</code> (Login), Guard, and Investigator stay 100% online.
          </p>
        </div>
        <button onClick={refresh} className="btn-ghost" disabled={loading}>
          <RefreshCw className={`w-4 h-4 ${loading ? 'animate-spin' : ''}`} />
          Refresh Health
        </button>
      </div>

      {/* Live Isolation Matrix */}
      <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-4">
        {services.map((svc) => {
          const ok = svc.status === 'healthy'
          return (
            <div
              key={svc.name}
              className={`panel p-4 flex flex-col justify-between gap-4 border ${
                ok ? 'border-emerald-500/30' : 'border-rose-500/60 bg-rose-950/20'
              }`}
            >
              <div>
                <div className="flex items-start justify-between gap-2">
                  <div>
                    <div className="font-mono text-sm font-bold text-slate-100">{svc.name}</div>
                    <div className="text-xs text-sky-400 font-mono">:{svc.port}</div>
                  </div>
                  <span
                    className={`inline-flex items-center gap-1 text-[11px] font-bold px-2 py-0.5 rounded-full ${
                      ok ? 'bg-emerald-500/15 text-emerald-300' : 'bg-rose-500/25 text-rose-300'
                    }`}
                  >
                    {ok ? <CheckCircle2 className="w-3.5 h-3.5" /> : <XCircle className="w-3.5 h-3.5" />}
                    {ok ? 'HEALTHY' : 'ISOLATED DOWN'}
                  </span>
                </div>
                <p className="text-xs text-slate-400 mt-2">{svc.role}</p>
                <div className="mt-3 flex flex-wrap gap-2 text-[11px] font-mono">
                  <span className="px-2 py-0.5 rounded bg-slate-800 text-slate-300">
                    Breaker: {svc.breaker?.breaker_state || 'CLOSED'}
                  </span>
                  <span className="px-2 py-0.5 rounded bg-slate-800 text-slate-300">
                    Latency: {svc.latency_ms !== null ? `${svc.latency_ms}ms` : '—'}
                  </span>
                </div>
              </div>
              <button
                onClick={() => toggle(svc)}
                className={ok ? 'btn-danger justify-center' : 'btn-ok justify-center'}
              >
                <Power className="w-3.5 h-3.5" />
                {ok ? `Crash ${svc.name} (Test Isolation)` : `Recover ${svc.name}`}
              </button>
            </div>
          )
        })}
      </div>

      {/* Live Independent Proof: Search vs Login */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        <div className="panel p-5 space-y-3">
          <div className="flex items-center gap-2 font-semibold">
            <Search className="w-4 h-4 text-sky-400" />
            Test Independent Search Backend (<code>search-service:8002</code>)
          </div>
          <div className="flex gap-2">
            <input
              value={searchQ}
              onChange={(e) => setSearchQ(e.target.value)}
              placeholder="Search nodes, scenarios, runbooks…"
              className="flex-1 rounded-xl bg-slate-900 border border-slate-700 px-3 py-2 text-sm"
            />
            <button onClick={testSearch} className="btn-primary">Search</button>
          </div>
          {searchErr && (
            <div className="p-3 rounded-xl bg-rose-500/15 border border-rose-500/40 text-xs text-rose-200 flex items-start gap-2">
              <ShieldAlert className="w-4 h-4 shrink-0 mt-0.5" />
              <span><strong>Isolated Error (503):</strong> {searchErr} — Login and all other backends are unaffected!</span>
            </div>
          )}
          {searchOut && (
            <div className="space-y-1.5 max-h-48 overflow-y-auto text-xs">
              <div className="text-emerald-400">
                Handled by <code>{searchOut.handled_by}</code> · {searchOut.count} match(es)
              </div>
              {(searchOut.results || []).slice(0, 6).map((r: any) => (
                <div key={r.id} className="p-2 rounded-lg bg-slate-900/80 border border-slate-800">
                  <span className="text-sky-400 font-mono mr-2">[{r.type}]</span>
                  <strong>{r.title}</strong>
                </div>
              ))}
            </div>
          )}
        </div>

        <div className="panel p-5 space-y-3">
          <div className="flex items-center gap-2 font-semibold">
            <UserCheck className="w-4 h-4 text-emerald-400" />
            Test Independent Login Backend (<code>auth-service:8001</code>)
          </div>
          <p className="text-xs text-slate-400">
            Even if <code>search-service</code> is crashed above, press Login to prove JWT authentication continues serving from <code>auth-service</code>.
          </p>
          <button onClick={testLogin} className="btn-ok">Authenticate as Change Approver</button>
          {loginErr && (
            <div className="p-3 rounded-xl bg-rose-500/15 border border-rose-500/40 text-xs text-rose-200">
              <strong>Isolated Error (503):</strong> {loginErr}
            </div>
          )}
          {loginOut && (
            <div className="p-3 rounded-xl bg-emerald-500/10 border border-emerald-500/35 text-xs space-y-1">
              <div className="text-emerald-300 font-semibold">
                ✅ Login succeeded via <code>{loginOut.handled_by}</code> (:{loginOut.port || 8001})
              </div>
              <div className="text-slate-300">
                User: {loginOut.user?.name} · Role: <code>{loginOut.user?.role}</code>
              </div>
              <div className="font-mono text-[10px] text-slate-500 truncate">
                JWT: {loginOut.access_token}
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  )
}
