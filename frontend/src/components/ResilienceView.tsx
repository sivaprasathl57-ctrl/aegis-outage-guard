import React, { useEffect, useState } from 'react'
import { AlertOctagon, BatteryCharging, Fingerprint, KeyRound, ShieldAlert } from 'lucide-react'
import { api } from '../api'

export const ResilienceView: React.FC = () => {
  const [mg, setMg] = useState<any>(null)
  const [islanding, setIslanding] = useState(true)
  const [session, setSession] = useState<any>(null)
  const [vcs, setVcs] = useState<any[]>([])
  const [vcProof, setVcProof] = useState<any>(null)
  const [cases, setCases] = useState<any[]>([])

  const loadAll = async () => {
    try {
      const [m, s, v, d] = await Promise.all([
        api.microgridOptimize({ solar_available_mw: 34, battery_soc_pct: 52, grid_available_mw: islanding ? 0 : 30, islanding_mode: islanding, service_demand_multiplier: 1.15 }),
        api.sessionState(),
        api.vcRegistry(),
        api.deepfakeCases(),
      ])
      setMg(m)
      setSession(s)
      setVcs(v.credentials || [])
      setCases(d.cases || [])
    } catch {
      // ignore offline preview
    }
  }

  useEffect(() => {
    loadAll()
  }, [islanding])

  const triggerHijack = async () => {
    await api.simulateHijack()
    setSession(await api.sessionState())
  }

  const runBreakGlass = async () => {
    await api.breakGlass('Emergency responder restoring 911 routing under verified ticket.')
    setSession(await api.sessionState())
  }

  const verifyAlertVC = async () => {
    const alertVc = vcs.find((v) => v.vc_type === 'OfficialAlertCredential') || vcs[0]
    if (!alertVc) return
    const pres = await api.vcPresent(alertVc.vc_id, ['role', 'alert_message'])
    const ver = await api.vcVerify(pres.presentation_sd_jwt, 'role', 'official_alert_publisher')
    setVcProof({ pres, ver })
  }

  const currentSess = session?.sessions?.[0]

  return (
    <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
      {/* M4 Microgrid */}
      <div className="panel p-5 space-y-3">
        <div className="flex items-center justify-between gap-2">
          <h3 className="font-bold flex items-center gap-2"><BatteryCharging className="w-5 h-5 text-emerald-400" />M4 Microgrid &amp; Load-Shedding</h3>
          <button onClick={() => setIslanding((v) => !v)} className={islanding ? 'btn-danger text-xs py-1' : 'btn-ghost text-xs py-1'}>
            {islanding ? 'Islanding: ON (Grid Off)' : 'Islanding: OFF (Grid On)'}
          </button>
        </div>
        {mg && (
          <>
            <div className="grid grid-cols-3 gap-2 text-xs text-center">
              <div className="p-2.5 rounded-lg bg-slate-900"><div className="text-slate-400">Solar</div><div className="font-bold text-amber-300">{mg.supply?.solar_used_mw} MW</div></div>
              <div className="p-2.5 rounded-lg bg-slate-900"><div className="text-slate-400">Battery</div><div className="font-bold text-sky-300">{mg.supply?.battery_used_mw} MW</div></div>
              <div className="p-2.5 rounded-lg bg-slate-900"><div className="text-slate-400">Critical Up</div><div className="font-bold text-emerald-300">{mg.critical_kept_up}</div></div>
            </div>
            <div className="text-[11px] text-slate-400">Solver: <code>{mg.solver}</code> · Hospitals &amp; 911 protected first.</div>
            <div className="space-y-1 text-xs max-h-40 overflow-y-auto">
              {(mg.served_loads || []).map((l: any) => (
                <div key={l.id} className="flex justify-between px-2.5 py-1.5 rounded bg-emerald-500/10 text-emerald-200">
                  <span>{l.name}</span><span>{l.scaled_demand_mw} MW · SERVED</span>
                </div>
              ))}
              {(mg.shed_loads || []).map((l: any) => (
                <div key={l.id} className="flex justify-between px-2.5 py-1.5 rounded bg-slate-800 text-slate-400">
                  <span>{l.name}</span><span>{l.scaled_demand_mw} MW · SHED</span>
                </div>
              ))}
            </div>
          </>
        )}
      </div>

      {/* M5 Continuous Session Auth */}
      <div className="panel p-5 space-y-3">
        <div className="flex items-center justify-between gap-2">
          <h3 className="font-bold flex items-center gap-2"><Fingerprint className="w-5 h-5 text-sky-400" />M5 Continuous Session Auth</h3>
          <span className={`text-xs font-bold px-2.5 py-0.5 rounded-full ${
            currentSess?.decision === 'lock' ? 'bg-rose-500/20 text-rose-300' :
            currentSess?.decision === 'step_up' ? 'bg-amber-500/20 text-amber-300' :
            'bg-emerald-500/20 text-emerald-300'
          }`}>
            {(currentSess?.decision || 'allow').toUpperCase()}
          </span>
        </div>
        <div className="flex items-end gap-4">
          <div className="text-4xl font-black text-sky-300">{currentSess?.trust_score ?? 93}</div>
          <div className="text-xs text-slate-400 pb-1">/ 100 rolling trust score<br />Hijacks blocked: {session?.hijacks_blocked ?? 0}</div>
        </div>
        <ul className="text-xs text-slate-300 space-y-1">
          {(currentSess?.reasons || []).map((r: string, i: number) => (
            <li key={i} className="p-2 rounded bg-slate-900/80 border border-slate-800">• {r}</li>
          ))}
        </ul>
        <div className="flex flex-wrap gap-2">
          <button onClick={triggerHijack} className="btn-danger text-xs"><ShieldAlert className="w-3.5 h-3.5" />Simulate Hijack</button>
          <button onClick={runBreakGlass} className="btn-ghost text-xs">Audited Break-Glass</button>
          <button onClick={async () => { await api.resetSession(); setSession(await api.sessionState()) }} className="btn-ok text-xs">Reset</button>
        </div>
      </div>

      {/* M6 Selective-Disclosure Digital ID */}
      <div className="panel p-5 space-y-3">
        <h3 className="font-bold flex items-center gap-2"><KeyRound className="w-5 h-5 text-amber-300" />M6 Selective-Disclosure Digital ID (SD-JWT)</h3>
        <p className="text-xs text-slate-400">
          Citizens &amp; operators prove exact predicates (<code>role == official_alert_publisher</code>) while keeping badge ID, clearance, and private claims hidden.
        </p>
        <button onClick={verifyAlertVC} className="btn-primary text-xs">Present &amp; Verify Official Alert Credential</button>
        {vcProof && (
          <div className="p-3 rounded-xl bg-emerald-500/10 border border-emerald-500/35 text-xs space-y-1">
            <div className="font-bold text-emerald-300">
              {vcProof.ver?.valid ? '✅ VERIFIED SELECTIVE-DISCLOSURE PROOF' : '❌ INVALID'}
            </div>
            <div className="text-slate-300">Disclosed: <code>{(vcProof.pres?.disclosed_claim_names || []).join(', ')}</code></div>
            <div className="text-slate-400">Kept Private: <code>{(vcProof.pres?.hidden_claim_names || []).join(', ')}</code></div>
            <div className="text-emerald-200 italic">&ldquo;{vcProof.ver?.verified_claims?.alert_message}&rdquo;</div>
          </div>
        )}
      </div>

      {/* M7 Deepfake & Misinformation Tracker */}
      <div className="panel p-5 space-y-3">
        <h3 className="font-bold flex items-center gap-2"><AlertOctagon className="w-5 h-5 text-rose-400" />M7 Deepfake &amp; Misinformation Tracker</h3>
        <div className="space-y-2 max-h-56 overflow-y-auto">
          {cases.map((c: any) => (
            <div key={c.case_id} className="p-3 rounded-xl bg-slate-900/80 border border-slate-800 text-xs space-y-1">
              <div className="flex justify-between gap-2">
                <strong className="text-slate-100">{c.title}</strong>
                <span className="text-rose-300 font-mono shrink-0">{Math.round(c.ensemble_risk_score * 100)}% risk</span>
              </div>
              <div className="text-slate-400">
                C2PA: <code>{c.c2pa_status}</code> · SLA: <strong>{c.sla_minutes}m</strong> · pHash: <code>{c.phash}</code>
                {c.reupload_match && <span className="text-amber-300 ml-1">· RE-UPLOAD MATCH!</span>}
              </div>
              <div className="text-slate-300">{c.explanations?.[0]}</div>
            </div>
          ))}
        </div>
      </div>
    </div>
  )
}
