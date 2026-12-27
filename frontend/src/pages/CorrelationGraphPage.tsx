import React, { useEffect, useState } from 'react'
import { ReactFlow, Background, Controls, NodeProps } from '@xyflow/react'
import '@xyflow/react/dist/style.css'
import { CheckCircle2, XCircle, ShieldAlert, GitCompare } from 'lucide-react'
import { api, statusBadgeClass, platformLabel } from '../lib/api'

function AccountNode({ data }: NodeProps<any>) {
  return (
    <div className="px-3.5 py-2.5 rounded-xl bg-slate-900 border-2 border-sky-500/70 shadow-lg min-w-[190px]">
      <div className="text-[10px] font-semibold uppercase text-sky-400">{data.subtitle}</div>
      <div className="text-xs font-mono font-bold text-white mt-0.5 truncate">{data.label}</div>
      <div className="text-[10px] text-slate-400 mt-1">Status: {data.status}</div>
    </div>
  )
}

function IndicatorNode({ data }: NodeProps<any>) {
  return (
    <div className={`px-3 py-2 rounded-full border-2 shadow-lg ${data.is_shared ? 'bg-amber-950/90 border-amber-400 text-amber-100' : 'bg-slate-800 border-slate-600 text-slate-200'}`}>
      <div className="text-[9px] font-bold uppercase tracking-wider text-center">{data.subtitle}</div>
      <div className="text-[11px] font-mono font-semibold text-center">{data.label}</div>
    </div>
  )
}

const nodeTypes = { account: AccountNode, indicator: IndicatorNode }

export default function CorrelationGraphPage({ user }: { user: any }) {
  const [graph, setGraph] = useState<{ nodes: any[]; edges: any[] }>({ nodes: [], edges: [] })
  const [matches, setMatches] = useState<any[]>([])
  const [notes, setNotes] = useState<Record<string, string>>({})

  function load() {
    api('/api/intelligence/graph').then((g) => setGraph({ nodes: g.nodes, edges: g.edges })).catch(() => {})
    api('/api/intelligence/correlations').then((m) => setMatches(m.items)).catch(() => {})
  }
  useEffect(load, [])

  async function review(id: string, status: string) {
    await api(`/api/intelligence/correlations/${id}/review`, {
      method: 'POST',
      body: JSON.stringify({ status, reviewer_note: notes[id] || undefined }),
    })
    load()
  }

  const canReview = ['admin', 'investigator', 'reviewer'].includes(user.role)

  return (
    <div className="space-y-5">
      <div>
        <h2 className="text-lg font-semibold text-white flex items-center gap-2">
          <GitCompare className="w-5 h-5 text-violet-400" /> Cross-Platform Intelligence Correlation &amp; Graph
        </h2>
        <p className="text-xs text-slate-400">
          Solid amber animated edges indicate exact shared identifiers (e.g., UPI/phone). Dashed cyan edges show weaker narrative or username similarities.
        </p>
      </div>

      <div className="rounded-lg bg-amber-500/10 border border-amber-500/30 p-3 text-xs text-amber-200 flex items-center gap-2">
        <ShieldAlert className="w-4 h-4 text-amber-400 shrink-0" />
        <span><strong>Important:</strong> Shared indicators and graph links represent investigative leads to verify — they do <strong>not</strong> establish that multiple accounts belong to the same individual.</span>
      </div>

      {/* Interactive React Flow Relationship Graph */}
      <div className="h-[430px] bg-slate-900 border border-slate-800 rounded-xl overflow-hidden">
        <ReactFlow nodes={graph.nodes} edges={graph.edges} nodeTypes={nodeTypes} fitView proOptions={{ hideAttribution: true }}>
          <Background color="#334155" gap={18} />
          <Controls />
        </ReactFlow>
      </div>

      {/* Correlation Match Review List */}
      <div className="space-y-3">
        <h3 className="text-sm font-semibold text-white">Suggested Account Links &amp; Contradictions ({matches.length})</h3>
        {matches.map((m) => (
          <div key={m.id} className="bg-slate-900 border border-slate-800 rounded-xl p-4 space-y-2.5">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="flex flex-wrap items-center gap-2 text-xs">
                <span className="font-semibold uppercase text-[10px] px-2 py-0.5 rounded bg-violet-500/15 border border-violet-500/30 text-violet-300">
                  {m.match_type.replace(/_/g, ' ')}
                </span>
                <span className={`text-[10px] px-2 py-0.5 rounded-full border uppercase ${statusBadgeClass(m.strength)}`}>{m.strength}</span>
                <span className="font-mono text-amber-300">{m.shared_value}</span>
                <span className="text-slate-400">({platformLabel(m.source_platform)}: {m.source_account} ↔ {platformLabel(m.target_platform)}: {m.target_account})</span>
              </div>
              <span className={`text-[10px] px-2 py-0.5 rounded-full border ${statusBadgeClass(m.status)}`}>{m.status}</span>
            </div>
            <p className="text-xs text-slate-300">{m.explanation}</p>
            {canReview && (
              <div className="flex flex-wrap items-center gap-2 pt-1">
                <input
                  value={notes[m.id] || ''}
                  onChange={(e) => setNotes({ ...notes, [m.id]: e.target.value })}
                  placeholder="Optional reviewer remarks..."
                  className="flex-1 min-w-[200px] bg-slate-950 border border-slate-700 rounded-lg px-2.5 py-1.5 text-xs text-white"
                />
                <button onClick={() => review(m.id, 'accepted')} className="bg-emerald-600/80 hover:bg-emerald-600 text-white text-xs px-3 py-1.5 rounded-lg flex items-center gap-1">
                  <CheckCircle2 className="w-3.5 h-3.5" /> Approve Lead
                </button>
                <button onClick={() => review(m.id, 'rejected')} className="bg-rose-600/80 hover:bg-rose-600 text-white text-xs px-3 py-1.5 rounded-lg flex items-center gap-1">
                  <XCircle className="w-3.5 h-3.5" /> Reject
                </button>
              </div>
            )}
          </div>
        ))}
      </div>
    </div>
  )
}
