import React, { useEffect, useState } from 'react'
import { Check, X, Edit3, Search } from 'lucide-react'
import { api, statusBadgeClass, platformLabel, fmtTime } from '../lib/api'

export default function IndicatorsPage({ user }: { user: any }) {
  const [items, setItems] = useState<any[]>([])
  const [cat, setCat] = useState('')
  const [label, setLabel] = useState('')
  const [query, setQuery] = useState('')
  const [editing, setEditing] = useState<any>(null)
  const [corrVal, setCorrVal] = useState('')
  const [note, setNote] = useState('')

  function load() {
    const params = new URLSearchParams()
    if (cat) params.set('category', cat)
    if (label) params.set('classification', label)
    api(`/api/intelligence/indicators?${params.toString()}`).then((d) => setItems(d.items)).catch(() => {})
  }
  useEffect(load, [cat, label])

  async function review(id: string, verification_status: string, corrected_value?: string, rnote?: string) {
    await api(`/api/intelligence/indicators/${id}/review`, {
      method: 'POST',
      body: JSON.stringify({ verification_status, corrected_value, note: rnote }),
    })
    setEditing(null)
    setCorrVal('')
    setNote('')
    load()
  }

  const filtered = items.filter((i) =>
    !query || (i.value + ' ' + i.category + ' ' + i.source_message_text).toLowerCase().includes(query.toLowerCase())
  )
  const canReview = ['admin', 'investigator', 'reviewer'].includes(user.role)

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <h2 className="text-lg font-semibold text-white">Extracted Investigative Identifiers</h2>
          <p className="text-xs text-slate-400">
            Every clue is linked to its immutable source message and labeled <strong className="text-amber-300">seen</strong> (observed), <strong className="text-sky-300">stated</strong> (unverified claim), or <strong className="text-slate-300">inferred</strong> (AI-derived).
          </p>
        </div>
        <div className="flex flex-wrap gap-2 text-xs">
          <div className="relative">
            <Search className="w-3.5 h-3.5 text-slate-500 absolute left-2.5 top-2.5" />
            <input value={query} onChange={(e) => setQuery(e.target.value)} placeholder="Search clue or message..." className="bg-slate-900 border border-slate-700 rounded-lg pl-8 pr-3 py-1.5 text-white" />
          </div>
          <select value={cat} onChange={(e) => setCat(e.target.value)} className="bg-slate-900 border border-slate-700 rounded-lg px-2.5 py-1.5 text-white">
            <option value="">All Categories</option>
            {['upi', 'phone', 'email', 'url', 'domain', 'bank_account', 'crypto_wallet', 'telegram_id', 'whatsapp_id', 'social_handle', 'name', 'location', 'organisation', 'product_scheme'].map((c) => (
              <option key={c} value={c}>{c.toUpperCase()}</option>
            ))}
          </select>
          <select value={label} onChange={(e) => setLabel(e.target.value)} className="bg-slate-900 border border-slate-700 rounded-lg px-2.5 py-1.5 text-white">
            <option value="">All Labels</option>
            <option value="seen">SEEN (Observed)</option>
            <option value="stated">STATED (Claimed)</option>
            <option value="inferred">INFERRED (AI)</option>
          </select>
        </div>
      </div>

      <div className="bg-slate-900 border border-slate-800 rounded-xl overflow-x-auto">
        <table className="w-full text-xs text-left">
          <thead className="bg-slate-950 text-slate-400 uppercase text-[10px] tracking-wider border-b border-slate-800">
            <tr>
              <th className="py-3 px-4">Identifier</th>
              <th className="py-3 px-3">Label</th>
              <th className="py-3 px-3">Platform / Source Msg</th>
              <th className="py-3 px-3">Conf.</th>
              <th className="py-3 px-3">Status</th>
              {canReview && <th className="py-3 px-4 text-right">Review</th>}
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-800/70">
            {filtered.map((i) => (
              <tr key={i.id} className="hover:bg-slate-800/30 align-top">
                <td className="py-3 px-4 max-w-xs">
                  <div className="text-[10px] text-sky-400 font-semibold uppercase">{i.category}</div>
                  <div className="font-mono text-white break-all">{i.corrected_value || i.value}</div>
                  {i.corrected_value && <div className="text-[10px] text-slate-500 line-through">Original: {i.value}</div>}
                  <div className="text-[10px] text-slate-400 mt-1">{i.explanation}</div>
                </td>
                <td className="py-3 px-3">
                  <span className={`text-[10px] uppercase px-2 py-0.5 rounded-full border ${statusBadgeClass(i.classification)}`}>{i.classification}</span>
                </td>
                <td className="py-3 px-3 max-w-md">
                  <div className="text-[10px] text-slate-400 mb-0.5">{platformLabel(i.platform)} · {fmtTime(i.source_message_time)}</div>
                  <p className="text-[11px] text-slate-300 bg-slate-950/70 border border-slate-800 rounded p-2 line-clamp-2">{i.source_message_text}</p>
                  <div className="text-[9px] text-slate-500 font-mono mt-0.5">SHA-256: {i.source_message_sha256?.slice(0, 14)}</div>
                </td>
                <td className="py-3 px-3 font-mono text-slate-300">{Math.round(i.confidence * 100)}%</td>
                <td className="py-3 px-3">
                  <span className={`text-[10px] px-2 py-0.5 rounded-full border ${statusBadgeClass(i.verification_status)}`}>{i.verification_status}</span>
                </td>
                {canReview && (
                  <td className="py-3 px-4 text-right whitespace-nowrap">
                    <div className="inline-flex gap-1">
                      <button onClick={() => review(i.id, 'accepted')} title="Accept" className="p-1.5 rounded bg-emerald-600/20 text-emerald-300 hover:bg-emerald-600/40"><Check className="w-3.5 h-3.5" /></button>
                      <button onClick={() => { setEditing(i); setCorrVal(i.corrected_value || i.value) }} title="Correct (preserves original)" className="p-1.5 rounded bg-sky-600/20 text-sky-300 hover:bg-sky-600/40"><Edit3 className="w-3.5 h-3.5" /></button>
                      <button onClick={() => review(i.id, 'rejected')} title="Reject" className="p-1.5 rounded bg-rose-600/20 text-rose-300 hover:bg-rose-600/40"><X className="w-3.5 h-3.5" /></button>
                    </div>
                  </td>
                )}
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      {editing && (
        <div className="fixed inset-0 bg-black/70 z-50 flex items-center justify-center p-4">
          <div className="bg-slate-900 border border-slate-700 rounded-xl w-full max-w-md p-5 space-y-3 text-xs">
            <h3 className="text-sm font-semibold text-white">Correct Extracted Indicator</h3>
            <p className="text-slate-400">Original extracted value <strong className="text-white font-mono">{editing.value}</strong> stays preserved separately.</p>
            <input value={corrVal} onChange={(e) => setCorrVal(e.target.value)} className="w-full bg-slate-950 border border-slate-700 rounded-lg px-3 py-2 text-white font-mono" />
            <textarea rows={2} value={note} onChange={(e) => setNote(e.target.value)} placeholder="Investigator correction note..." className="w-full bg-slate-950 border border-slate-700 rounded-lg px-3 py-2 text-white" />
            <div className="flex justify-end gap-2">
              <button onClick={() => setEditing(null)} className="px-3 py-1.5 rounded border border-slate-700 text-slate-300">Cancel</button>
              <button onClick={() => review(editing.id, 'corrected', corrVal, note)} className="px-3 py-1.5 rounded bg-sky-600 text-white font-semibold">Save Correction</button>
            </div>
          </div>
        </div>
      )}
    </div>
  )
}
