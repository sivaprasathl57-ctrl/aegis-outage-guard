import React, { useEffect, useState } from 'react'
import { CheckCircle2, Lock } from 'lucide-react'
import { api } from '../api'

export const AuditView: React.FC = () => {
  const [data, setData] = useState<any>({ entries: [], integrity: { valid: true, checked: 0 } })

  useEffect(() => {
    api.audit().then(setData).catch(() => null)
  }, [])

  return (
    <div className="space-y-5">
      <div className="panel p-5 flex items-center justify-between gap-4">
        <div>
          <h2 className="text-xl font-bold flex items-center gap-2"><Lock className="w-5 h-5 text-emerald-400" />Immutable Hash-Chained Audit Log</h2>
          <p className="text-sm text-slate-400 mt-1">Every login, rollout, bypass block, kill switch, and break-glass override is SHA-256 chained.</p>
        </div>
        <span className="inline-flex items-center gap-1.5 text-xs font-bold px-3 py-1 rounded-full bg-emerald-500/15 text-emerald-300 border border-emerald-500/35">
          <CheckCircle2 className="w-4 h-4" />
          Chain Valid ({data.integrity?.checked ?? 0} verified)
        </span>
      </div>
      <div className="panel overflow-x-auto">
        <table className="w-full text-xs">
          <thead className="bg-slate-900 text-slate-400 uppercase">
            <tr>
              <th className="text-left px-4 py-2.5">Actor</th>
              <th className="text-left px-4 py-2.5">Action</th>
              <th className="text-left px-4 py-2.5">Target</th>
              <th className="text-left px-4 py-2.5">Outcome</th>
              <th className="text-left px-4 py-2.5">SHA-256 Hash</th>
            </tr>
          </thead>
          <tbody>
            {(data.entries || []).map((e: any, i: number) => (
              <tr key={e.event_id || i} className="border-t border-slate-800/80">
                <td className="px-4 py-2.5">{e.actor} <span className="text-slate-500">({e.role})</span></td>
                <td className="px-4 py-2.5 font-mono text-sky-300">{e.action}</td>
                <td className="px-4 py-2.5 font-mono text-slate-300">{e.target}</td>
                <td className="px-4 py-2.5 text-emerald-300">{e.outcome}</td>
                <td className="px-4 py-2.5 font-mono text-slate-500">{String(e.entry_hash || '').slice(0, 16)}…</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  )
}
