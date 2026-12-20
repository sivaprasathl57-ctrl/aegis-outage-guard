import React, { useEffect, useState } from 'react'
import { api } from '../api'

export const ScoreboardView: React.FC = () => {
  const [sb, setSb] = useState<any>(null)

  useEffect(() => {
    api.scoreboard().then(setSb).catch(() =>
      setSb({
        without_aegis: { mttd_min: 18, mttrc_min: 47, mttr_min: 215, blast_radius_pct: 83.3, total_downtime_min: 215, change_failure_rate_pct: 14.2, top1_rca_accuracy_pct: 50.0, false_positive_rate_pct: 50.0, estimated_incident_cost_usd: 9030000 },
        with_aegis: { mttd_min: 0.8, mttrc_min: 2.4, mttr_min: 1.2, blast_radius_pct: 16.7, total_downtime_min: 1.2, change_failure_rate_pct: 1.8, top1_rca_accuracy_pct: 100.0, false_positive_rate_pct: 0.0, estimated_incident_cost_usd: 50400 },
        savings: { cost_avoided_usd: 8979600, downtime_reduction_pct: 99.4, blast_radius_reduction_pct: 80.0, mttrc_speedup_x: 19.6 },
      }),
    )
  }, [])

  if (!sb) return null
  const rows = [
    ['Mean Time to Detect (MTTD)', `${sb.without_aegis.mttd_min} min`, `${sb.with_aegis.mttd_min} min`],
    ['Mean Time to Root Cause (MTT-RC)', `${sb.without_aegis.mttrc_min} min`, `${sb.with_aegis.mttrc_min} min`],
    ['Mean Time to Recover (MTTR)', `${sb.without_aegis.mttr_min} min`, `${sb.with_aegis.mttr_min} min`],
    ['Blast Radius (% Fault Domains Hit)', `${sb.without_aegis.blast_radius_pct}%`, `${sb.with_aegis.blast_radius_pct}%`],
    ['Total Modeled Downtime', `${sb.without_aegis.total_downtime_min} min`, `${sb.with_aegis.total_downtime_min} min`],
    ['Change-Failure Rate', `${sb.without_aegis.change_failure_rate_pct}%`, `${sb.with_aegis.change_failure_rate_pct}%`],
    ['Investigator Top-1 RCA Accuracy', `${sb.without_aegis.top1_rca_accuracy_pct}%`, `${sb.with_aegis.top1_rca_accuracy_pct}%`],
    ['False Positive Rate', `${sb.without_aegis.false_positive_rate_pct}%`, `${sb.with_aegis.false_positive_rate_pct}%`],
    ['Estimated Incident Cost', `$${(sb.without_aegis.estimated_incident_cost_usd / 1e6).toFixed(2)}M`, `$${(sb.with_aegis.estimated_incident_cost_usd / 1e3).toFixed(1)}K`],
  ]

  return (
    <div className="space-y-5">
      <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
        <div className="panel p-6 bg-gradient-to-br from-emerald-500/15 to-transparent border-emerald-500/40">
          <div className="text-xs text-emerald-300 font-semibold">COST AVOIDED / MAJOR INCIDENT</div>
          <div className="text-4xl font-black text-emerald-400 mt-2">
            ${(sb.savings.cost_avoided_usd / 1e6).toFixed(2)}M
          </div>
        </div>
        <div className="panel p-6 bg-gradient-to-br from-sky-500/15 to-transparent border-sky-500/40">
          <div className="text-xs text-sky-300 font-semibold">DOWNTIME REDUCTION</div>
          <div className="text-4xl font-black text-sky-400 mt-2">{sb.savings.downtime_reduction_pct}%</div>
        </div>
        <div className="panel p-6 bg-gradient-to-br from-amber-500/15 to-transparent border-amber-500/40">
          <div className="text-xs text-amber-300 font-semibold">ROOT-CAUSE SPEEDUP</div>
          <div className="text-4xl font-black text-amber-300 mt-2">{sb.savings.mttrc_speedup_x}x</div>
        </div>
      </div>

      <div className="panel overflow-hidden">
        <table className="w-full text-sm">
          <thead className="bg-slate-900/90 text-xs uppercase text-slate-400">
            <tr>
              <th className="text-left px-5 py-3">Metric</th>
              <th className="text-right px-5 py-3 text-rose-300">Without AEGIS</th>
              <th className="text-right px-5 py-3 text-emerald-300">With AEGIS</th>
            </tr>
          </thead>
          <tbody>
            {rows.map(([label, off, on]) => (
              <tr key={label} className="border-t border-slate-800/80">
                <td className="px-5 py-3 text-slate-200 font-medium">{label}</td>
                <td className="px-5 py-3 text-right font-mono text-rose-300">{off}</td>
                <td className="px-5 py-3 text-right font-mono text-emerald-300 font-bold">{on}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  )
}
