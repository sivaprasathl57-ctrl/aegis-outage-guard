import React, { useEffect, useState } from 'react'
import { BarChart2, Bot, FileText, GitCommit, SearchCheck, Send, Sparkles } from 'lucide-react'
import { api } from '../api'
import { IncidentReport } from '../types'

const SUGGESTED_QUESTIONS = [
  'Why did checkout fail?',
  'What changed before the outage?',
  'Is this an attack or internal change?',
  'What if Safe Change Guard had been on?',
  'What is the stock price tomorrow?', // anti-hallucination trap -> returns "unknown"
]

export const InvestigatorView: React.FC<{
  incident: IncidentReport | null
  onInvestigated: (inc: IncidentReport) => void
}> = ({ incident, onInvestigated }) => {
  const [busy, setBusy] = useState(false)
  const [question, setQuestion] = useState('')
  const [chat, setChat] = useState<Array<{ q: string; a: string; cites: string[] }>>([])
  const [benchmark, setBenchmark] = useState<any>(null)
  const [benchBusy, setBenchBusy] = useState(false)

  useEffect(() => {
    api.benchmark().then(setBenchmark).catch(() => null)
  }, [])

  const runInvestigate = async () => {
    setBusy(true)
    try {
      const inc = await api.analyze()
      onInvestigated(inc)
    } finally {
      setBusy(false)
    }
  }

  const sendAsk = async (q: string) => {
    if (!q.trim()) return
    const res = await api.ask(q, incident?.incident_id)
    setChat((prev) => [{ q, a: res.answer, cites: res.citations || [] }, ...prev])
    setQuestion('')
  }

  const rerunBenchmark = async () => {
    setBenchBusy(true)
    try {
      setBenchmark(await api.runBenchmark())
    } finally {
      setBenchBusy(false)
    }
  }

  return (
    <div className="space-y-5">
      <div className="panel p-5 flex flex-wrap items-center justify-between gap-4">
        <div>
          <h2 className="text-xl font-bold flex items-center gap-2">
            <SearchCheck className="w-5 h-5 text-sky-400" />
            M3 Outage Investigator <span className="text-xs px-2 py-0.5 rounded-full bg-sky-500/20 text-sky-300">HERO MODULE</span>
          </h2>
          <p className="text-sm text-slate-400 mt-1">
            Reverse-PageRank causal RCA, cascade tracer, &ldquo;What changed?&rdquo; engine, cause classifier, counterfactual simulator &amp; strictly cited Q&amp;A.
          </p>
        </div>
        <button onClick={runInvestigate} disabled={busy} className="btn-primary">
          <Sparkles className="w-4 h-4" />
          {busy ? 'Investigating…' : 'Run Root-Cause Investigation'}
        </button>
      </div>

      {!incident ? (
        <div className="panel p-10 text-center space-y-3">
          <div className="text-slate-300 font-semibold">No active investigation yet</div>
          <p className="text-sm text-slate-400 max-w-lg mx-auto">
            Click Demo Beat 4 (or inject a fault via Chaos Lab) and press <strong>Run Root-Cause Investigation</strong> to trace the origin, cascade path, and evidence.
          </p>
        </div>
      ) : (
        <div className="grid grid-cols-1 xl:grid-cols-3 gap-4">
          {/* Origin & Ranking */}
          <div className="panel p-5 space-y-4 xl:col-span-2">
            <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
              <div className="p-3 rounded-xl bg-rose-500/10 border border-rose-500/35">
                <div className="text-[11px] text-rose-300">ORIGIN FAILURE</div>
                <div className="font-mono text-xs font-bold mt-1">{incident.origin_node || 'none'}</div>
              </div>
              <div className="p-3 rounded-xl bg-sky-500/10 border border-sky-500/35">
                <div className="text-[11px] text-sky-300">CAUSE VERDICT</div>
                <div className="text-xs font-bold uppercase mt-1">{incident.cause_classification?.category}</div>
                <div className="text-[10px] text-slate-400">{Math.round((incident.cause_classification?.confidence || 0) * 100)}% conf</div>
              </div>
              <div className="p-3 rounded-xl bg-emerald-500/10 border border-emerald-500/35">
                <div className="text-[11px] text-emerald-300">ALERT STORM COLLAPSED</div>
                <div className="text-sm font-bold mt-1">{incident.raw_alert_count} → {incident.cluster_count} cluster</div>
              </div>
              <div className="p-3 rounded-xl bg-amber-500/10 border border-amber-500/35">
                <div className="text-[11px] text-amber-300">ANALYSIS LATENCY</div>
                <div className="text-sm font-bold mt-1">{incident.analysis_latency_ms} ms</div>
              </div>
            </div>

            <div>
              <h3 className="text-sm font-semibold mb-2">Top-N Causal Root-Cause Ranking (with Evidence)</h3>
              <div className="space-y-2">
                {(incident.root_cause_ranking || []).slice(0, 4).map((c, idx) => (
                  <div key={c.node_id} className={`p-3 rounded-xl border ${idx === 0 ? 'bg-rose-950/20 border-rose-500/45' : 'bg-slate-900/70 border-slate-800'}`}>
                    <div className="flex justify-between items-center text-sm">
                      <span><strong>#{idx + 1}</strong> {c.node_name} <code className="text-xs text-slate-400">({c.node_id})</code></span>
                      <span className="font-mono text-xs text-sky-300">{(c.confidence * 100).toFixed(1)}%</span>
                    </div>
                    <ul className="mt-1.5 space-y-0.5 text-[11px] text-slate-400">
                      {c.evidence.map((ev) => (
                        <li key={ev.id}><code className="text-emerald-400">[{ev.id}]</code> {ev.summary}</li>
                      ))}
                    </ul>
                  </div>
                ))}
              </div>
            </div>

            <div className="p-4 rounded-xl bg-sky-500/10 border border-sky-500/30 text-sm">
              <div className="font-semibold text-sky-300 mb-1">Counterfactual Simulation (Guard ON vs OFF)</div>
              <p className="text-slate-200">{incident.counterfactual?.statement}</p>
            </div>

            <div>
              <h3 className="text-sm font-semibold mb-2 flex items-center gap-1.5">
                <GitCommit className="w-4 h-4 text-amber-400" />
                &ldquo;What Changed?&rdquo; Ranked Correlation
              </h3>
              <div className="space-y-1.5 text-xs">
                {(incident.what_changed || []).slice(0, 4).map((ch) => (
                  <div key={ch.event_id} className="flex items-center justify-between p-2.5 rounded-lg bg-slate-900/70 border border-slate-800">
                    <div>
                      <code className="text-emerald-400 mr-2">[{ch.event_id}]</code>
                      <strong>{ch.title}</strong> <span className="text-slate-400">on {ch.target_node} · -{ch.time_delta_sec}s</span>
                    </div>
                    <span className="font-mono text-amber-300">score {ch.score.toFixed(2)}</span>
                  </div>
                ))}
              </div>
            </div>
          </div>

          {/* Right column: Ask the Incident + Runbook */}
          <div className="space-y-4">
            <div className="panel p-5 space-y-3">
              <h3 className="text-sm font-semibold flex items-center gap-2">
                <Bot className="w-4 h-4 text-sky-400" />
                Ask the Incident (Cited Evidence Only)
              </h3>
              <div className="flex flex-wrap gap-1.5">
                {SUGGESTED_QUESTIONS.map((sq) => (
                  <button
                    key={sq}
                    onClick={() => sendAsk(sq)}
                    className="text-[11px] px-2.5 py-1 rounded-full bg-slate-800 hover:bg-slate-700 text-slate-300 border border-slate-700"
                  >
                    {sq}
                  </button>
                ))}
              </div>
              <form
                onSubmit={(e) => {
                  e.preventDefault()
                  sendAsk(question)
                }}
                className="flex gap-2"
              >
                <input
                  value={question}
                  onChange={(e) => setQuestion(e.target.value)}
                  placeholder="Ask anything about this outage…"
                  className="flex-1 rounded-xl bg-slate-900 border border-slate-700 px-3 py-2 text-sm"
                />
                <button type="submit" className="btn-primary px-3"><Send className="w-4 h-4" /></button>
              </form>
              <div className="space-y-2 max-h-64 overflow-y-auto">
                {chat.map((c, i) => (
                  <div key={i} className="p-3 rounded-xl bg-slate-900/90 border border-slate-800 text-xs space-y-1">
                    <div className="text-sky-300 font-semibold">Q: {c.q}</div>
                    <div className="text-slate-200 leading-relaxed">{c.a}</div>
                    {c.cites.length > 0 && (
                      <div className="text-[10px] text-emerald-400 font-mono">
                        Citations: {c.cites.join(', ')}
                      </div>
                    )}
                  </div>
                ))}
              </div>
            </div>

            <div className="panel p-5 space-y-2">
              <h3 className="text-sm font-semibold flex items-center gap-2">
                <FileText className="w-4 h-4 text-emerald-400" />
                Auto-Generated Runbook
              </h3>
              <ol className="space-y-2 text-xs">
                {(incident.runbook || []).map((s) => (
                  <li key={s.step} className="p-2.5 rounded-lg bg-slate-900/80 border border-slate-800">
                    <span className="font-bold text-amber-300 mr-1.5">[{s.priority}]</span>
                    {s.action}
                  </li>
                ))}
              </ol>
            </div>
          </div>
        </div>
      )}

      {/* Benchmark Panel */}
      <div className="panel p-5 space-y-3">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h3 className="font-semibold flex items-center gap-2">
            <BarChart2 className="w-4 h-4 text-emerald-400" />
            36-Scenario Labeled Benchmark (AEGIS M3 vs Threshold-Alert Baseline)
          </h3>
          <button onClick={rerunBenchmark} disabled={benchBusy} className="btn-ghost text-xs">
            {benchBusy ? 'Evaluating 36 Scenarios…' : 'Re-Run Live Benchmark'}
          </button>
        </div>
        {benchmark ? (
          <div className="grid grid-cols-2 md:grid-cols-4 gap-3 text-center">
            <div className="p-3 rounded-xl bg-slate-900/80 border border-emerald-500/30">
              <div className="text-[11px] text-slate-400">Top-1 Accuracy</div>
              <div className="text-2xl font-black text-emerald-400">{benchmark.aegis?.top1_accuracy_pct}%</div>
              <div className="text-[10px] text-slate-500">vs {benchmark.baseline_threshold_triage?.top1_accuracy_pct}% baseline</div>
            </div>
            <div className="p-3 rounded-xl bg-slate-900/80 border border-sky-500/30">
              <div className="text-[11px] text-slate-400">Top-3 Accuracy</div>
              <div className="text-2xl font-black text-sky-400">{benchmark.aegis?.top3_accuracy_pct}%</div>
              <div className="text-[10px] text-slate-500">vs {benchmark.baseline_threshold_triage?.top3_accuracy_pct}% baseline</div>
            </div>
            <div className="p-3 rounded-xl bg-slate-900/80 border border-amber-500/30">
              <div className="text-[11px] text-slate-400">Cause Accuracy</div>
              <div className="text-2xl font-black text-amber-300">{benchmark.aegis?.cause_accuracy_pct}%</div>
              <div className="text-[10px] text-slate-500">Attack / Change / HW / 3rd</div>
            </div>
            <div className="p-3 rounded-xl bg-slate-900/80 border border-slate-700">
              <div className="text-[11px] text-slate-400">False Positive Rate</div>
              <div className="text-2xl font-black text-emerald-300">{benchmark.aegis?.false_positive_rate_pct}%</div>
              <div className="text-[10px] text-slate-500">vs {benchmark.baseline_threshold_triage?.false_positive_rate_pct}% baseline</div>
            </div>
          </div>
        ) : (
          <div className="text-xs text-slate-400">Connect backend to load live benchmark metrics.</div>
        )}
      </div>
    </div>
  )
}
