import React, { useState } from 'react'
import { AlertTriangle, X } from 'lucide-react'
import { TopologyNode } from '../types'

interface Props {
  open: boolean
  nodes: TopologyNode[]
  onClose: () => void
  onInject: (nodeId: string, faultType: string, severity: number) => Promise<void>
}

const FAULTS = [
  { id: 'bad_config', label: 'Bad Config Rollout' },
  { id: 'storage_corruption', label: 'Storage Checksum Corruption' },
  { id: 'dns_failure', label: 'Anycast DNS / Routing Failure' },
  { id: 'power_trip', label: 'Substation Power Trip' },
  { id: 'ddos_spike', label: 'Volumetric DDoS Spike (Sim)' },
  { id: 'third_party_outage', label: 'Upstream Vendor / Utility Outage' },
  { id: 'hardware_degrade', label: 'NVMe / Hardware Degradation' },
]

export const ChaosDrawer: React.FC<Props> = ({ open, nodes, onClose, onInject }) => {
  const [nodeId, setNodeId] = useState('sto-primary-west')
  const [faultType, setFaultType] = useState('bad_config')
  const [severity, setSeverity] = useState(0.92)
  const [busy, setBusy] = useState(false)

  if (!open) return null

  return (
    <div className="fixed inset-0 z-50 bg-black/65 backdrop-blur-sm flex justify-end">
      <div className="w-full max-w-md bg-[#0b1222] border-l border-[#1b2944] p-6 flex flex-col gap-5">
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-2">
            <AlertTriangle className="w-5 h-5 text-rose-400" />
            <h3 className="text-lg font-bold">Judge Chaos Lab</h3>
          </div>
          <button onClick={onClose} className="p-1.5 rounded-lg hover:bg-slate-800" aria-label="Close drawer">
            <X className="w-5 h-5" />
          </button>
        </div>
        <p className="text-sm text-slate-400">
          Break anything yourself! Inject a contained synthetic fault and watch it propagate across the city dependency graph, then let the Investigator pinpoint the cause.
        </p>

        <label className="space-y-1.5 block">
          <span className="text-xs font-semibold text-slate-300">Target Component</span>
          <select
            value={nodeId}
            onChange={(e) => setNodeId(e.target.value)}
            className="w-full rounded-xl bg-slate-900 border border-slate-700 px-3 py-2 text-sm"
          >
            {nodes.map((n) => (
              <option key={n.id} value={n.id}>
                [{n.layer.toUpperCase()}] {n.name} ({n.region})
              </option>
            ))}
          </select>
        </label>

        <label className="space-y-1.5 block">
          <span className="text-xs font-semibold text-slate-300">Fault Pattern</span>
          <select
            value={faultType}
            onChange={(e) => setFaultType(e.target.value)}
            className="w-full rounded-xl bg-slate-900 border border-slate-700 px-3 py-2 text-sm"
          >
            {FAULTS.map((f) => (
              <option key={f.id} value={f.id}>
                {f.label}
              </option>
            ))}
          </select>
        </label>

        <label className="space-y-1.5 block">
          <span className="text-xs font-semibold text-slate-300">Severity: {Math.round(severity * 100)}%</span>
          <input
            type="range"
            min="0.3"
            max="1.0"
            step="0.05"
            value={severity}
            onChange={(e) => setSeverity(Number(e.target.value))}
            className="w-full accent-rose-500"
          />
        </label>

        <button
          disabled={busy}
          className="btn-danger justify-center py-3 text-base"
          onClick={async () => {
            setBusy(true)
            try {
              await onInject(nodeId, faultType, severity)
              onClose()
            } finally {
              setBusy(false)
            }
          }}
        >
          Inject Live Fault
        </button>
      </div>
    </div>
  )
}
