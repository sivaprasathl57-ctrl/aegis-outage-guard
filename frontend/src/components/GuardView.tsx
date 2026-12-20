import React, { useEffect, useState } from 'react'
import { Ban, OctagonX, Play, Snowflake, ShieldCheck } from 'lucide-react'
import { api } from '../api'

export const GuardView: React.FC<{ onChange?: () => void }> = ({ onChange }) => {
  const [state, setState] = useState<any>(null)
  const [msg, setMsg] = useState<string | null>(null)
  const [err, setErr] = useState<string | null>(null)

  const refresh = async () => {
    try {
      setState(await api.guardState())
    } catch {
      setState({
        policy: { freeze_active: false, kill_switch_engaged: false, allowed_stages: [1, 5, 25, 100] },
        bypass_attempts_blocked: 0,
        rollbacks_executed: 0,
        changes: [],
      })
    }
  }

  useEffect(() => {
    refresh()
  }, [])

  const submit = async (isBad: boolean) => {
    setErr(null)
    setMsg(null)
    try {
      const chg = await api.createChange({
        title: isBad ? 'storage-replication-timeout-v4.2' : 'edge-cache-tuning-v2.8',
        change_type: 'config',
        target_node: isBad ? 'sto-primary-west' : 'net-edge-frontdoor',
        region: 'west',
        fault_domain: 'fd-west-1',
        risk_level: isBad ? 'critical' : 'medium',
        author: 'operator',
        is_bad: isBad,
      })
      setMsg(`Submitted ${chg.change_id} → deployed to 1% canary in ${chg.fault_domain}.`)
      await refresh()
      onChange?.()
    } catch (e: any) {
      setErr(e.message)
    }
  }

  const advance = async (cid: string) => {
    setErr(null)
    setMsg(null)
    const res = await api.advanceChange(cid)
    setMsg(
      res.status === 'rolled_back'
        ? `Auto-rollback triggered at ${res.stage_pct}% — blast radius contained!`
        : `Change ${cid} promoted to ${res.stage_pct}% (${res.status}).`,
    )
    await refresh()
    onChange?.()
  }

  const testBypass = async () => {
    setMsg(null)
    setErr(null)
    try {
      await api.bypassAttempt()
    } catch (e: any) {
      setErr(`POLICY ENFORCED (HTTP 409): ${e.message || 'Tooling cannot bypass 1% -> 5% -> 25% -> 100% gradual rollout.'}`)
    }
    await refresh()
  }

  const toggleKill = async () => {
    const next = !state?.policy?.kill_switch_engaged
    await api.killSwitch(next)
    setMsg(next ? 'Global Kill Switch ENGAGED — all active rollouts halted.' : 'Global Kill Switch released.')
    await refresh()
  }

  const toggleFreeze = async () => {
    const next = !state?.policy?.freeze_active
    await api.freeze(next)
    setMsg(next ? 'Freeze Window ACTIVE — new changes blocked.' : 'Freeze Window lifted.')
    await refresh()
  }

  const policy = state?.policy || {}
  return (
    <div className="space-y-5">
      <div className="panel p-5 flex flex-wrap items-center justify-between gap-4">
        <div>
          <h2 className="text-xl font-bold flex items-center gap-2">
            <ShieldCheck className="w-5 h-5 text-emerald-400" />
            M2 Safe Change Guard
          </h2>
          <p className="text-sm text-slate-400 mt-1">
            Enforced progressive rollout <code className="text-sky-300">1% → 5% → 25% → 100%</code> by region &amp; fault domain.
            No pipeline can bypass gradual rollout.
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          <button onClick={() => submit(true)} className="btn-danger">Submit Bad Change (1%)</button>
          <button onClick={() => submit(false)} className="btn-ok">Submit Healthy Change (1%)</button>
          <button onClick={testBypass} className="btn-ghost"><Ban className="w-4 h-4 text-amber-400" />Try Bypass (Blocked)</button>
          <button onClick={toggleFreeze} className={policy.freeze_active ? 'btn-primary' : 'btn-ghost'}>
            <Snowflake className="w-4 h-4" />{policy.freeze_active ? 'Lift Freeze' : 'Freeze Window'}
          </button>
          <button onClick={toggleKill} className={policy.kill_switch_engaged ? 'btn-ok' : 'btn-danger'}>
            <OctagonX className="w-4 h-4" />{policy.kill_switch_engaged ? 'Release Kill Switch' : 'Kill Switch'}
          </button>
        </div>
      </div>

      {msg && <div className="p-3 rounded-xl bg-emerald-500/10 border border-emerald-500/40 text-sm text-emerald-200">{msg}</div>}
      {err && <div className="p-3 rounded-xl bg-amber-500/15 border border-amber-500/45 text-sm text-amber-200">{err}</div>}

      <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
        <div className="panel p-4">
          <div className="text-xs text-slate-400">Auto-Rollbacks Executed</div>
          <div className="text-3xl font-black text-emerald-400 mt-1">{state?.rollbacks_executed ?? 0}</div>
        </div>
        <div className="panel p-4">
          <div className="text-xs text-slate-400">Bypass Attempts Blocked</div>
          <div className="text-3xl font-black text-amber-400 mt-1">{state?.bypass_attempts_blocked ?? 0}</div>
        </div>
        <div className="panel p-4">
          <div className="text-xs text-slate-400">Safety Gate State</div>
          <div className="text-lg font-bold mt-2">
            {policy.kill_switch_engaged ? (
              <span className="text-rose-400">KILL SWITCH ENGAGED</span>
            ) : policy.freeze_active ? (
              <span className="text-sky-300">FREEZE ACTIVE</span>
            ) : (
              <span className="text-emerald-400">ENFORCING 1%→100%</span>
            )}
          </div>
        </div>
      </div>

      <div className="panel p-5 space-y-3">
        <h3 className="font-semibold">Rollout Pipeline</h3>
        {(!state?.changes || state.changes.length === 0) ? (
          <div className="text-sm text-slate-400 py-6 text-center">
            No changes submitted yet. Click &ldquo;Submit Bad Change (1%)&rdquo; to watch Safe Change Guard catch &amp; auto-rollback at 1%!
          </div>
        ) : (
          <div className="space-y-3">
            {state.changes.map((c: any) => (
              <div key={c.change_id} className="p-4 rounded-xl bg-slate-900/70 border border-slate-800 space-y-3">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div>
                    <span className="font-mono text-xs text-sky-400 mr-2">{c.change_id}</span>
                    <strong className="text-sm">{c.title}</strong>
                    <span className="text-xs text-slate-400 ml-2">→ {c.target_node} ({c.fault_domain})</span>
                  </div>
                  <div className="flex items-center gap-2">
                    <span className={`text-xs font-bold px-2.5 py-0.5 rounded-full ${
                      c.status === 'rolled_back' ? 'bg-sky-500/20 text-sky-300' :
                      c.status === 'blocked_by_policy' ? 'bg-amber-500/20 text-amber-300' :
                      c.status === 'completed' ? 'bg-emerald-500/20 text-emerald-300' :
                      'bg-slate-700 text-slate-200'
                    }`}>
                      {c.status.toUpperCase()}
                    </span>
                    {(c.status.startsWith('canary') || c.status.startsWith('rolling')) && (
                      <button onClick={() => advance(c.change_id)} className="btn-primary py-1 text-xs">
                        <Play className="w-3 h-3" />Evaluate Health Gate
                      </button>
                    )}
                  </div>
                </div>
                <div className="flex items-center gap-2">
                  {[1, 5, 25, 100].map((st) => (
                    <div
                      key={st}
                      className={`flex-1 h-2 rounded-full ${
                        c.status === 'rolled_back' && st === c.stage_pct
                          ? 'bg-rose-500'
                          : c.stage_pct >= st && c.status !== 'blocked_by_policy'
                          ? 'bg-emerald-400'
                          : 'bg-slate-800'
                      }`}
                    />
                  ))}
                  <span className="text-xs font-mono text-slate-400 w-12 text-right">{c.stage_pct}%</span>
                </div>
                {c.stages_history?.length > 0 && (
                  <div className="text-xs text-slate-400">
                    Latest: {c.stages_history[c.stages_history.length - 1].note}
                  </div>
                )}
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  )
}
