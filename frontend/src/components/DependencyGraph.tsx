import React from 'react'
import { NodeState, TopologyEdge, TopologyNode } from '../types'

interface Props {
  nodes: TopologyNode[]
  edges: TopologyEdge[]
  states: Record<string, NodeState>
  cascadeEdges?: Array<{ source: string; target: string }>
  selectedNodeId?: string | null
  onSelectNode?: (nodeId: string) => void
}

const LAYER_LABELS = [
  { label: 'POWER', y: 70 },
  { label: 'NETWORK', y: 185 },
  { label: 'STORAGE', y: 300 },
  { label: 'COMPUTE', y: 415 },
  { label: 'APPS', y: 530 },
  { label: 'CITIZEN', y: 645 },
]

function nodeColor(st?: NodeState) {
  if (!st) return { fill: '#0f172a', stroke: '#334155', text: '#cbd5e1' }
  if (st.is_origin || st.status === 'critical')
    return { fill: 'rgba(239,68,68,0.22)', stroke: '#ef4444', text: '#fecaca' }
  if (st.status === 'degraded')
    return { fill: 'rgba(245,158,11,0.20)', stroke: '#f59e0b', text: '#fde68a' }
  if (st.status === 'shed')
    return { fill: 'rgba(148,163,184,0.18)', stroke: '#64748b', text: '#cbd5e1' }
  if (st.status === 'contained')
    return { fill: 'rgba(56,189,248,0.20)', stroke: '#38bdf8', text: '#bae6fd' }
  return { fill: 'rgba(16,185,129,0.14)', stroke: '#10b981', text: '#d1fae5' }
}

export const DependencyGraph: React.FC<Props> = ({
  nodes,
  edges,
  states,
  cascadeEdges = [],
  selectedNodeId,
  onSelectNode,
}) => {
  const byId = Object.fromEntries(nodes.map((n) => [n.id, n]))
  const cascadeSet = new Set(cascadeEdges.map((e) => `${e.source}->${e.target}`))

  return (
    <div className="w-full overflow-x-auto rounded-xl bg-[#070d1b] border border-[#1b2944]">
      <svg viewBox="0 0 980 715" className="w-full h-auto min-w-[740px]" role="img" aria-label="City dependency graph">
        <defs>
          <marker id="arrow" markerWidth="8" markerHeight="8" refX="7" refY="3.5" orient="auto">
            <polygon points="0 0, 8 3.5, 0 7" fill="#334155" />
          </marker>
          <marker id="arrow-red" markerWidth="8" markerHeight="8" refX="7" refY="3.5" orient="auto">
            <polygon points="0 0, 8 3.5, 0 7" fill="#ef4444" />
          </marker>
        </defs>

        {/* Layer guides */}
        {LAYER_LABELS.map((l) => (
          <g key={l.label}>
            <line x1="95" y1={l.y} x2="955" y2={l.y} stroke="#111e36" strokeDasharray="3 6" />
            <text x="14" y={l.y + 4} fill="#475569" fontSize="10" fontWeight="700" letterSpacing="1.4">
              {l.label}
            </text>
          </g>
        ))}

        {/* Edges */}
        {edges.map((e) => {
          const s = byId[e.source]
          const t = byId[e.target]
          if (!s || !t) return null
          const ss = states[e.source]
          const ts = states[e.target]
          const isCascade =
            cascadeSet.has(`${e.source}->${e.target}`) ||
            (ss && (ss.status === 'critical' || ss.is_origin) && ts && (ts.status === 'critical' || ts.status === 'degraded'))
          return (
            <line
              key={`${e.source}-${e.target}`}
              x1={s.x + 55}
              y1={s.y + 20}
              x2={t.x + 55}
              y2={t.y - 20}
              stroke={isCascade ? '#ef4444' : '#253554'}
              strokeWidth={isCascade ? 2.6 : 1.3}
              opacity={isCascade ? 0.95 : 0.72}
              className={isCascade ? 'cascade-edge' : ''}
              markerEnd={isCascade ? 'url(#arrow-red)' : 'url(#arrow)'}
            />
          )
        })}

        {/* Nodes */}
        {nodes.map((n) => {
          const st = states[n.id]
          const colors = nodeColor(st)
          const selected = selectedNodeId === n.id
          return (
            <g
              key={n.id}
              transform={`translate(${n.x - 25}, ${n.y - 22})`}
              className="cursor-pointer"
              onClick={() => onSelectNode?.(n.id)}
            >
              {st?.is_origin && (
                <rect
                  x="-5"
                  y="-5"
                  width="170"
                  height="54"
                  rx="14"
                  fill="none"
                  stroke="#ef4444"
                  strokeWidth="2"
                  opacity="0.7"
                >
                  <animate attributeName="opacity" values="0.9;0.2;0.9" dur="1.3s" repeatCount="indefinite" />
                </rect>
              )}
              <rect
                width="160"
                height="44"
                rx="10"
                fill={colors.fill}
                stroke={selected ? '#38bdf8' : colors.stroke}
                strokeWidth={selected ? 2.6 : 1.5}
              />
              <text x="10" y="17" fill={colors.text} fontSize="10.5" fontWeight="700">
                {n.name.length > 22 ? n.name.slice(0, 21) + '…' : n.name}
              </text>
              <text x="10" y="33" fill="#94a3b8" fontSize="9.5">
                {st ? `${st.health.toFixed(0)}% · ${st.latency_ms.toFixed(0)}ms` : '—'}
                {st?.is_origin ? ' · ORIGIN' : st?.status === 'contained' ? ' · 1% SAFE' : st?.status === 'shed' ? ' · SHED' : ''}
              </text>
            </g>
          )
        })}
      </svg>
    </div>
  )
}
