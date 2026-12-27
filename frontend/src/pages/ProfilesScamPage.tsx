import React, { useEffect, useState } from 'react'
import { UserCheck, ShieldAlert, CheckCircle2 } from 'lucide-react'
import { api, statusBadgeClass, platformLabel } from '../lib/api'

export default function ProfilesScamPage({ user }: { user: any }) {
  const [profiles, setProfiles] = useState<any[]>([])
  const [scams, setScams] = useState<any[]>([])

  function load() {
    api('/api/intelligence/profiles').then((d) => setProfiles(d.items)).catch(() => {})
    api('/api/intelligence/scam-analyses').then((d) => setScams(d.items)).catch(() => {})
  }
  useEffect(load, [])

  async function verifyScam(id: string, status: string) {
    await api(`/api/intelligence/scam-analyses/${id}/verify?status=${status}`, { method: 'POST' })
    load()
  }

  const canReview = ['admin', 'investigator', 'reviewer'].includes(user.role)

  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-lg font-semibold text-white flex items-center gap-2">
          <UserCheck className="w-5 h-5 text-teal-400" /> Suspect Account Profiles &amp; Modus Operandi Analysis
        </h2>
        <p className="text-xs text-slate-400">Evidence-linked intelligence summaries — treated as investigative leads pending verification, never conclusive identification.</p>
      </div>

      {/* Scam Classifications */}
      <div className="grid md:grid-cols-2 gap-4">
        {scams.map((s) => (
          <div key={s.id} className="bg-slate-900 border border-slate-800 rounded-xl p-4 space-y-3">
            <div className="flex items-start justify-between gap-2">
              <div>
                <div className="text-[10px] uppercase tracking-wider text-sky-400">{platformLabel(s.platform)} · {s.account}</div>
                <h3 className="text-sm font-semibold text-white mt-0.5">{s.category}</h3>
              </div>
              <span className="text-xs font-mono text-amber-300">{Math.round(s.confidence * 100)}%</span>
            </div>
            <p className="text-xs text-slate-300">{s.explanation}</p>
            <div className="space-y-1.5">
              {(s.behavioural_patterns || []).map((p: any, idx: number) => (
                <div key={idx} className="bg-slate-950/70 border border-slate-800 rounded-lg p-2.5 text-[11px]">
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-semibold text-slate-200 flex items-center gap-1"><ShieldAlert className="w-3.5 h-3.5 text-amber-400" /> {p.pattern}</span>
                    <span className={`text-[9px] uppercase px-1.5 py-0.5 rounded border ${statusBadgeClass(p.severity)}`}>{p.severity}</span>
                  </div>
                  <p className="text-slate-400 mt-0.5">{p.description}</p>
                  <div className="text-[10px] text-slate-500 font-mono mt-0.5">Matched: {p.matched_terms?.join(', ')}</div>
                </div>
              ))}
            </div>
            <div className="flex items-center justify-between pt-2 border-t border-slate-800 text-xs">
              <span className={`text-[10px] px-2 py-0.5 rounded-full border ${statusBadgeClass(s.verification_status)}`}>Status: {s.verification_status}</span>
              {canReview && s.verification_status === 'pending' && (
                <button onClick={() => verifyScam(s.id, 'accepted')} className="text-emerald-400 hover:text-emerald-200 flex items-center gap-1 text-[11px]">
                  <CheckCircle2 className="w-3.5 h-3.5" /> Confirm Hypothesis
                </button>
              )}
            </div>
          </div>
        ))}
      </div>

      {/* Account Profiles */}
      <h3 className="text-sm font-semibold text-white">Structured Account Profiles ({profiles.length})</h3>
      <div className="grid md:grid-cols-2 gap-4">
        {profiles.map((p) => (
          <div key={p.id} className="bg-slate-900 border border-slate-800 rounded-xl p-5 space-y-3 text-xs">
            <div className="flex items-start justify-between gap-2">
              <div>
                <div className="text-[10px] text-teal-400 uppercase font-semibold">{platformLabel(p.platform)}</div>
                <div className="text-base font-mono font-bold text-white">{p.account_identifier}</div>
                <div className="text-[11px] text-slate-400">{p.fraud_type}</div>
              </div>
              <span className={`text-[10px] px-2 py-0.5 rounded-full border ${statusBadgeClass(p.verification_status)}`}>{p.verification_status}</span>
            </div>
            <p className="text-slate-300 leading-relaxed">{p.findings_summary}</p>
            <div className="grid grid-cols-2 gap-2 bg-slate-950/70 border border-slate-800 rounded-lg p-3 text-[11px]">
              <div><span className="text-slate-500 block">Disclosed Names</span><span className="text-slate-200">{p.disclosed_names?.join(', ') || '—'}</span></div>
              <div><span className="text-slate-500 block">Claimed Locations</span><span className="text-slate-200">{p.claimed_locations?.join(', ') || '—'}</span></div>
              <div><span className="text-slate-500 block">Financial IDs</span><span className="text-amber-300 font-mono">{p.financial_identifiers?.map((x: any) => x.value).join(', ') || '—'}</span></div>
              <div><span className="text-slate-500 block">Websites</span><span className="text-sky-300 break-all">{p.websites?.slice(0, 2).join(', ') || '—'}</span></div>
            </div>
            {p.contradictions?.length > 0 && (
              <div className="bg-rose-500/10 border border-rose-500/25 rounded-lg p-2.5 text-[11px] text-rose-200">
                <strong>Contradictions:</strong> {p.contradictions[0]}
              </div>
            )}
            {p.unresolved_questions?.length > 0 && (
              <div>
                <span className="text-[10px] uppercase text-slate-500 block mb-1">Unresolved Questions</span>
                <ul className="list-disc pl-4 text-slate-300 space-y-0.5 text-[11px]">
                  {p.unresolved_questions.map((q: string, idx: number) => <li key={idx}>{q}</li>)}
                </ul>
              </div>
            )}
          </div>
        ))}
      </div>
    </div>
  )
}
