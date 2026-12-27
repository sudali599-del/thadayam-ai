import React, { useEffect, useState } from 'react'
import {
  Briefcase, MessageSquare, KeyRound, GitCompare, AlertTriangle,
  ShieldCheck, ArrowRight, Activity, Plug,
} from 'lucide-react'
import { BarChart, Bar, XAxis, YAxis, Tooltip, ResponsiveContainer, Cell } from 'recharts'
import { api, statusBadgeClass, fmtTime } from '../lib/api'

interface Props {
  onNavigate: (tab: string, payload?: any) => void
}

const COLORS = ['#0ea5e9', '#14b8a6', '#f59e0b', '#a78bfa', '#fb7185', '#34d399']

export default function OverviewPage({ onNavigate }: Props) {
  const [stats, setStats] = useState<any>(null)
  const [alerts, setAlerts] = useState<any[]>([])
  const [connectors, setConnectors] = useState<any[]>([])
  const [cases, setCases] = useState<any[]>([])

  useEffect(() => {
    Promise.all([
      api('/api/cases/overview/stats'),
      api('/api/alerts?unread_only=false'),
      api('/api/connectors'),
      api('/api/cases'),
    ]).then(([s, a, c, cs]) => {
      setStats(s)
      setAlerts(a.items.slice(0, 6))
      setConnectors(c.items)
      setCases(cs.items)
    }).catch(() => {})
  }, [])

  if (!stats) return <div className="p-8 text-slate-400 text-sm">Loading command center telemetry...</div>

  const kpis = [
    { label: 'Active Cases', value: stats.active_cases, sub: `${stats.total_cases} total`, icon: Briefcase, color: 'text-sky-400', tab: 'cases' },
    { label: 'Conversations', value: stats.total_conversations, sub: `${stats.active_conversations} active · ${stats.paused_conversations} paused`, icon: MessageSquare, color: 'text-teal-400', tab: 'conversations' },
    { label: 'Extracted Clues', value: stats.total_indicators, sub: `${stats.total_messages} immutable msgs`, icon: KeyRound, color: 'text-amber-400', tab: 'indicators' },
    { label: 'Cross-Platform Leads', value: stats.total_correlations, sub: `${stats.pending_correlations} pending review`, icon: GitCompare, color: 'text-violet-400', tab: 'correlation' },
    { label: 'Pending Approvals', value: stats.pending_approvals, sub: `${stats.unread_alerts} unread alerts`, icon: AlertTriangle, color: 'text-rose-400', tab: 'alerts' },
  ]

  return (
    <div className="space-y-6">
      <div className="rounded-xl bg-amber-500/10 border border-amber-500/25 px-4 py-3 flex items-center justify-between gap-4">
        <div className="flex items-center gap-2.5 text-xs text-amber-200">
          <ShieldCheck className="w-4 h-4 text-amber-400 shrink-0" />
          <span>
            <strong>Investigative Lead Standard:</strong> Shared UPIs, phones, and domains are potential leads to verify — never conclusive proof that multiple accounts belong to one person.
          </span>
        </div>
        <button onClick={() => onNavigate('correlation')} className="text-xs font-medium text-amber-300 hover:text-amber-100 whitespace-nowrap flex items-center gap-1">
          Review Leads <ArrowRight className="w-3.5 h-3.5" />
        </button>
      </div>

      {/* KPI Strip */}
      <div className="grid grid-cols-2 lg:grid-cols-5 gap-4">
        {kpis.map((k) => {
          const Icon = k.icon
          return (
            <button
              key={k.label}
              onClick={() => onNavigate(k.tab)}
              className="text-left bg-slate-900 border border-slate-800 hover:border-slate-700 rounded-xl p-4 transition"
            >
              <div className="flex items-center justify-between mb-3">
                <span className="text-xs text-slate-400 font-medium">{k.label}</span>
                <Icon className={`w-4 h-4 ${k.color}`} />
              </div>
              <div className="text-2xl font-bold text-white">{k.value}</div>
              <div className="text-[11px] text-slate-500 mt-1">{k.sub}</div>
            </button>
          )
        })}
      </div>

      <div className="grid lg:grid-cols-3 gap-6">
        {/* Scam Distribution Chart */}
        <div className="lg:col-span-2 bg-slate-900 border border-slate-800 rounded-xl p-5">
          <div className="flex items-center justify-between mb-4">
            <h2 className="text-sm font-semibold text-white flex items-center gap-2">
              <Activity className="w-4 h-4 text-sky-400" /> Extracted Indicator Breakdown
            </h2>
            <span className="text-[11px] text-slate-500">Seen · Stated · Inferred</span>
          </div>
          <div className="h-60">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={stats.indicator_distribution}>
                <XAxis dataKey="name" stroke="#64748b" fontSize={11} tickLine={false} />
                <YAxis stroke="#64748b" fontSize={11} tickLine={false} allowDecimals={false} />
                <Tooltip contentStyle={{ background: '#0f172a', border: '1px solid #334155', borderRadius: 8, fontSize: 12 }} />
                <Bar dataKey="count" radius={[6, 6, 0, 0]}>
                  {stats.indicator_distribution.map((_: any, idx: number) => (
                    <Cell key={idx} fill={COLORS[idx % COLORS.length]} />
                  ))}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        {/* Connector Health Card */}
        <div className="bg-slate-900 border border-slate-800 rounded-xl p-5">
          <div className="flex items-center justify-between mb-4">
            <h2 className="text-sm font-semibold text-white flex items-center gap-2">
              <Plug className="w-4 h-4 text-teal-400" /> Platform Connectors
            </h2>
            <button onClick={() => onNavigate('connectors')} className="text-xs text-sky-400 hover:underline">Manage</button>
          </div>
          <div className="space-y-2.5">
            {connectors.map((c) => (
              <div key={c.id} className="flex items-center justify-between gap-2 bg-slate-950/60 border border-slate-800/80 rounded-lg px-3 py-2">
                <div className="min-w-0">
                  <div className="text-xs font-medium text-slate-200 truncate">{c.display_name}</div>
                  <div className="text-[10px] text-slate-500 truncate">{c.account_identifier}</div>
                </div>
                <span className={`text-[10px] font-medium px-2 py-0.5 rounded-full border shrink-0 ${statusBadgeClass(c.status)}`}>
                  {c.status}
                </span>
              </div>
            ))}
          </div>
        </div>
      </div>

      <div className="grid lg:grid-cols-2 gap-6">
        {/* Recent Cases */}
        <div className="bg-slate-900 border border-slate-800 rounded-xl p-5">
          <div className="flex items-center justify-between mb-4">
            <h2 className="text-sm font-semibold text-white">Active Investigation Cases</h2>
            <button onClick={() => onNavigate('cases')} className="text-xs text-sky-400 hover:underline">View all</button>
          </div>
          <div className="space-y-3">
            {cases.map((c) => (
              <div key={c.id} className="bg-slate-950/60 border border-slate-800 rounded-lg p-3.5">
                <div className="flex items-center justify-between gap-2 mb-1">
                  <span className="text-xs font-mono text-sky-400">{c.case_ref}</span>
                  <span className={`text-[10px] px-2 py-0.5 rounded-full border ${statusBadgeClass(c.status)}`}>{c.status}</span>
                </div>
                <div className="text-sm font-medium text-white">{c.title}</div>
                <div className="text-[11px] text-slate-400 mt-1 flex gap-3">
                  <span>{c.cybercrime_category}</span>
                  <span>· {c.conversation_count} chats</span>
                  <span>· {c.indicator_count} clues</span>
                  <span>· {c.correlation_count} leads</span>
                </div>
              </div>
            ))}
          </div>
        </div>

        {/* Live Alerts Feed */}
        <div className="bg-slate-900 border border-slate-800 rounded-xl p-5">
          <div className="flex items-center justify-between mb-4">
            <h2 className="text-sm font-semibold text-white">Real-Time Intelligence Alerts</h2>
            <button onClick={() => onNavigate('alerts')} className="text-xs text-sky-400 hover:underline">Open feed</button>
          </div>
          <div className="space-y-2.5">
            {alerts.map((a) => (
              <div key={a.id} className="bg-slate-950/60 border border-slate-800 rounded-lg p-3 flex items-start gap-3">
                <span className={`mt-1 w-2 h-2 rounded-full shrink-0 ${a.severity === 'critical' ? 'bg-rose-500' : a.severity === 'high' ? 'bg-amber-400' : 'bg-sky-400'}`} />
                <div className="min-w-0 flex-1">
                  <div className="flex items-center justify-between gap-2">
                    <span className="text-xs font-medium text-slate-100 truncate">{a.title}</span>
                    <span className="text-[10px] text-slate-500 shrink-0">{fmtTime(a.created_at)}</span>
                  </div>
                  <p className="text-[11px] text-slate-400 mt-0.5 line-clamp-2">{a.description}</p>
                </div>
              </div>
            ))}
          </div>
        </div>
      </div>
    </div>
  )
}
