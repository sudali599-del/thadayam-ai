import React, { useEffect, useState } from 'react'
import {
  Pause, Play, Hand, Square, Sparkles, Send, HelpCircle,
  CheckCircle2, ShieldCheck, AlertTriangle, Hash, Languages,
} from 'lucide-react'
import { api, statusBadgeClass, platformLabel, fmtTime } from '../lib/api'

export default function ConversationsPage({ user }: { user: any }) {
  const [list, setList] = useState<any[]>([])
  const [selectedId, setSelectedId] = useState<string>('')
  const [detail, setDetail] = useState<any>(null)
  const [platformFilter, setPlatformFilter] = useState('')
  const [manualText, setManualText] = useState('')
  const [busy, setBusy] = useState(false)
  const [banner, setBanner] = useState('')

  function loadList() {
    const q = platformFilter ? `?platform=${platformFilter}` : ''
    api(`/api/conversations${q}`).then((d) => {
      setList(d.items)
      if (!selectedId && d.items.length > 0) setSelectedId(d.items[0].id)
    }).catch(() => {})
  }

  function loadDetail(id: string) {
    if (!id) return
    api(`/api/conversations/${id}`).then(setDetail).catch(() => {})
  }

  useEffect(loadList, [platformFilter])
  useEffect(() => { loadDetail(selectedId) }, [selectedId])

  async function control(action: string) {
    setBusy(true)
    setBanner('')
    try {
      await api(`/api/conversations/${selectedId}/control/${action}`, { method: 'POST' })
      loadList()
      loadDetail(selectedId)
      setBanner(`Action '${action}' executed and logged in audit trail.`)
    } catch (err: any) {
      setBanner(`Error: ${err.message}`)
    } finally {
      setBusy(false)
    }
  }

  async function sendManual(e: React.FormEvent) {
    e.preventDefault()
    if (!manualText.trim()) return
    setBusy(true)
    try {
      await api(`/api/conversations/${selectedId}/manual-reply`, {
        method: 'POST',
        body: JSON.stringify({ content: manualText }),
      })
      setManualText('')
      loadDetail(selectedId)
      loadList()
    } catch (err: any) {
      setBanner(`Error: ${err.message}`)
    } finally {
      setBusy(false)
    }
  }

  async function suggestAI() {
    setBusy(true)
    setBanner('')
    try {
      await api(`/api/conversations/${selectedId}/ai-suggest`, { method: 'POST' })
      loadDetail(selectedId)
      setBanner('Multi-agent pipeline completed — review "Why this question?" panel on the right.')
    } catch (err: any) {
      setBanner(`Error: ${err.message}`)
    } finally {
      setBusy(false)
    }
  }

  async function approveSendAI(actionId: string) {
    setBusy(true)
    try {
      await api(`/api/conversations/${selectedId}/ai-actions/${actionId}/approve-send`, { method: 'POST' })
      loadDetail(selectedId)
      loadList()
      setBanner('AI follow-up approved and sent within scope.')
    } catch (err: any) {
      setBanner(`Error: ${err.message}`)
    } finally {
      setBusy(false)
    }
  }

  const latestQuestion = detail?.ai_actions?.find((a: any) => a.action_type === 'follow_up_question')
  const conv = detail?.conversation
  const canControl = ['admin', 'investigator'].includes(user.role)

  return (
    <div className="grid lg:grid-cols-12 gap-4 h-[calc(100vh-140px)] min-h-[600px]">
      {/* Left: Unified Inbox */}
      <div className="lg:col-span-3 bg-slate-900 border border-slate-800 rounded-xl flex flex-col overflow-hidden">
        <div className="p-3 border-b border-slate-800">
          <h3 className="text-xs font-semibold text-white mb-2">Unified Conversations ({list.length})</h3>
          <select
            value={platformFilter}
            onChange={(e) => setPlatformFilter(e.target.value)}
            className="w-full bg-slate-950 border border-slate-700 rounded-lg px-2.5 py-1.5 text-xs text-slate-200"
          >
            <option value="">All Platforms</option>
            <option value="telegram">Telegram</option>
            <option value="instagram">Instagram DM</option>
            <option value="whatsapp">WhatsApp</option>
            <option value="messenger">Messenger</option>
            <option value="x">X (Twitter)</option>
            <option value="ecommerce">E-Commerce Sites</option>
            <option value="test_harness">Test Harness</option>
          </select>
        </div>
        <div className="flex-1 overflow-y-auto divide-y divide-slate-800/70">
          {list.map((c) => (
            <button
              key={c.id}
              onClick={() => setSelectedId(c.id)}
              className={`w-full text-left p-3 transition ${selectedId === c.id ? 'bg-sky-500/10 border-l-2 border-sky-400' : 'hover:bg-slate-800/40'}`}
            >
              <div className="flex items-center justify-between gap-1 mb-1">
                <span className="text-[10px] font-semibold uppercase tracking-wider text-sky-400">{platformLabel(c.platform)}</span>
                <span className={`text-[9px] px-1.5 py-0.5 rounded-full border ${statusBadgeClass(c.status)}`}>{c.status}</span>
              </div>
              <div className="text-xs font-medium text-white truncate">{c.remote_display_name}</div>
              <div className="text-[10px] text-slate-400 truncate mt-0.5">{c.last_message_preview || 'No messages yet'}</div>
              <div className="flex items-center gap-2 mt-1.5 text-[10px] text-slate-500">
                <span className="uppercase">{c.language_detected}</span>
                <span>· {c.indicator_count} clues</span>
                {c.is_simulated && <span className="text-amber-400">· SIM</span>}
              </div>
            </button>
          ))}
        </div>
      </div>

      {/* Center: Immutable Message Timeline & Investigator Controls */}
      <div className="lg:col-span-5 bg-slate-900 border border-slate-800 rounded-xl flex flex-col overflow-hidden">
        {conv ? (
          <>
            <div className="p-3.5 border-b border-slate-800 space-y-2.5">
              <div className="flex items-start justify-between gap-2">
                <div>
                  <div className="flex items-center gap-2">
                    <h3 className="text-sm font-semibold text-white">{conv.remote_display_name}</h3>
                    <span className={`text-[10px] px-2 py-0.5 rounded-full border ${statusBadgeClass(conv.status)}`}>{conv.status}</span>
                  </div>
                  <div className="text-[11px] text-slate-400 font-mono">{platformLabel(conv.platform)} · {conv.remote_account_id} · Turn {conv.turn_count}/{conv.max_turns}</div>
                </div>
                {conv.fraud_category && (
                  <span className="text-[10px] bg-rose-500/15 border border-rose-500/30 text-rose-300 px-2 py-0.5 rounded-md shrink-0">
                    {conv.fraud_category}
                  </span>
                )}
              </div>

              {canControl && (
                <div className="flex flex-wrap gap-1.5">
                  {conv.approval_status !== 'approved' && (
                    <button disabled={busy} onClick={() => control('approve')} className="text-[11px] bg-emerald-600 hover:bg-emerald-500 text-white px-2.5 py-1 rounded flex items-center gap-1">
                      <CheckCircle2 className="w-3 h-3" /> Approve
                    </button>
                  )}
                  {conv.status === 'Active' ? (
                    <button disabled={busy} onClick={() => control('pause')} className="text-[11px] bg-amber-600/80 hover:bg-amber-600 text-white px-2.5 py-1 rounded flex items-center gap-1">
                      <Pause className="w-3 h-3" /> Pause
                    </button>
                  ) : (
                    <button disabled={busy} onClick={() => control('resume')} className="text-[11px] bg-sky-600/80 hover:bg-sky-600 text-white px-2.5 py-1 rounded flex items-center gap-1">
                      <Play className="w-3 h-3" /> Resume
                    </button>
                  )}
                  <button disabled={busy} onClick={() => control('takeover')} className="text-[11px] bg-indigo-600/80 hover:bg-indigo-600 text-white px-2.5 py-1 rounded flex items-center gap-1">
                    <Hand className="w-3 h-3" /> Take Over
                  </button>
                  <button disabled={busy} onClick={() => control('terminate')} className="text-[11px] bg-rose-700/80 hover:bg-rose-600 text-white px-2.5 py-1 rounded flex items-center gap-1">
                    <Square className="w-3 h-3" /> End
                  </button>
                  <button
                    disabled={busy || conv.approval_status !== 'approved'}
                    onClick={() => control('toggle_auto')}
                    className={`text-[11px] px-2.5 py-1 rounded border ${conv.autonomous_enabled ? 'bg-emerald-600/30 border-emerald-500 text-emerald-200' : 'bg-slate-800 border-slate-700 text-slate-300'}`}
                  >
                    Auto-Reply: {conv.autonomous_enabled ? 'ON' : 'OFF'}
                  </button>
                  <button disabled={busy} onClick={suggestAI} className="text-[11px] ml-auto bg-teal-600 hover:bg-teal-500 text-white px-2.5 py-1 rounded flex items-center gap-1">
                    <Sparkles className="w-3 h-3" /> Run AI Agents
                  </button>
                </div>
              )}

              {banner && <div className="text-[11px] bg-slate-950 border border-slate-700 text-sky-300 px-2.5 py-1.5 rounded">{banner}</div>}
            </div>

            <div className="flex-1 overflow-y-auto p-4 space-y-3">
              {detail.messages.map((m: any) => {
                const isIn = m.direction === 'in'
                return (
                  <div key={m.id} className={`flex flex-col ${isIn ? 'items-start' : 'items-end'}`}>
                    <div className={`max-w-[88%] rounded-xl px-3.5 py-2.5 border text-xs leading-relaxed ${
                      isIn
                        ? 'bg-slate-800 border-slate-700 text-slate-100'
                        : m.sender_type === 'ai'
                          ? 'bg-sky-900/40 border-sky-700/50 text-sky-50'
                          : 'bg-teal-900/40 border-teal-700/50 text-teal-50'
                    }`}>
                      <div className="flex items-center justify-between gap-3 mb-1 text-[10px] text-slate-400">
                        <span className="font-semibold">{m.sender_name || m.sender_type}</span>
                        <span className="flex items-center gap-1"><Languages className="w-3 h-3" /> {m.language.toUpperCase()}</span>
                      </div>
                      <p className="whitespace-pre-wrap">{m.content}</p>
                      {m.attachments?.length > 0 && (
                        <div className="mt-2 p-2 rounded bg-slate-950/70 border border-slate-700 text-[10px] text-amber-300 font-mono">
                          Attachment / QR: {m.attachments[0].qr_text || m.attachments[0].filename}
                        </div>
                      )}
                      <div className="mt-1.5 flex items-center gap-2 text-[9px] text-slate-500 font-mono">
                        <span>{fmtTime(m.timestamp)}</span>
                        <span className="flex items-center gap-0.5"><Hash className="w-2.5 h-2.5" />{m.sha256_hash.slice(0, 10)}</span>
                        <span>· {m.delivery_status}</span>
                      </div>
                    </div>
                  </div>
                )
              })}
            </div>

            {canControl && (
              <form onSubmit={sendManual} className="p-3 border-t border-slate-800 flex gap-2">
                <input
                  value={manualText}
                  onChange={(e) => setManualText(e.target.value)}
                  placeholder="Manual investigator reply (overrides AI)..."
                  className="flex-1 bg-slate-950 border border-slate-700 rounded-lg px-3 py-2 text-xs text-white focus:outline-none focus:border-sky-500"
                />
                <button disabled={busy} type="submit" className="bg-sky-600 hover:bg-sky-500 text-white px-3 py-2 rounded-lg text-xs font-medium flex items-center gap-1">
                  <Send className="w-3.5 h-3.5" /> Send
                </button>
              </form>
            )}
          </>
        ) : (
          <div className="p-8 text-xs text-slate-500">Select a conversation to inspect immutable records and controls.</div>
        )}
      </div>

      {/* Right: "Why this question?" Explainable AI Panel + Clues */}
      <div className="lg:col-span-4 bg-slate-900 border border-slate-800 rounded-xl flex flex-col overflow-hidden">
        <div className="p-3.5 border-b border-slate-800 flex items-center gap-2">
          <HelpCircle className="w-4 h-4 text-amber-400" />
          <h3 className="text-xs font-semibold text-white">Why this question? (Explainable AI)</h3>
        </div>
        <div className="flex-1 overflow-y-auto p-4 space-y-4">
          {latestQuestion ? (
            <div className="rounded-xl bg-slate-950 border border-amber-500/30 p-3.5 space-y-3">
              <div className="flex items-center justify-between gap-2">
                <span className="text-[10px] font-semibold uppercase tracking-wider text-amber-300">{latestQuestion.gap_identified}</span>
                <span className={`text-[10px] px-1.5 py-0.5 rounded border ${latestQuestion.safety_passed ? 'bg-emerald-500/15 text-emerald-300 border-emerald-500/30' : 'bg-rose-500/15 text-rose-300 border-rose-500/30'}`}>
                  {latestQuestion.safety_passed ? 'Safety OK' : 'Escalation'}
                </span>
              </div>

              {latestQuestion.contradiction_detected && (
                <div className="text-[11px] bg-rose-500/15 border border-rose-500/30 text-rose-200 rounded-lg p-2 flex gap-2">
                  <AlertTriangle className="w-4 h-4 shrink-0" />
                  <span><strong>Contradiction:</strong> {latestQuestion.contradiction_detected}</span>
                </div>
              )}

              <div>
                <div className="text-[10px] text-slate-500 uppercase mb-1">Suggested Follow-Up ({latestQuestion.language.toUpperCase()})</div>
                <p className="text-xs text-white bg-slate-900 border border-slate-800 rounded-lg p-2.5 leading-relaxed">{latestQuestion.proposed_text}</p>
              </div>

              <div>
                <div className="text-[10px] text-slate-500 uppercase mb-1">Reasoning &amp; Triggering Source</div>
                <p className="text-xs text-slate-300 leading-relaxed">{latestQuestion.reasoning}</p>
                <div className="mt-1.5 text-[10px] text-slate-500 font-mono">
                  Prompt Msg ID(s): {(latestQuestion.prompt_message_ids || []).map((id: string) => id.slice(0, 8)).join(', ')} · {latestQuestion.llm_backend} · {latestQuestion.latency_ms}ms
                </div>
              </div>

              <div className="grid grid-cols-2 gap-1.5 text-[10px]">
                {Object.entries(latestQuestion.safety_checks || {}).map(([k, v]: [string, any]) => (
                  <div key={k} className="flex items-center gap-1 text-slate-400">
                    <ShieldCheck className={`w-3 h-3 ${v ? 'text-emerald-400' : 'text-rose-400'}`} />
                    <span className="truncate">{k.replace(/_/g, ' ')}</span>
                  </div>
                ))}
              </div>

              {!latestQuestion.executed && canControl && (
                <button
                  disabled={busy || !latestQuestion.safety_passed}
                  onClick={() => approveSendAI(latestQuestion.id)}
                  className="w-full bg-sky-600 hover:bg-sky-500 disabled:opacity-40 text-white text-xs font-semibold py-2 rounded-lg transition"
                >
                  Approve &amp; Send Suggested Follow-Up
                </button>
              )}
              {latestQuestion.executed && (
                <div className="text-[11px] text-emerald-400 flex items-center gap-1"><CheckCircle2 className="w-3.5 h-3.5" /> Already sent</div>
              )}
            </div>
          ) : (
            <p className="text-xs text-slate-500">Click "Run AI Agents" to generate a clue-driven follow-up question and explanation.</p>
          )}

          {/* Extracted Indicators in this chat */}
          <div>
            <h4 className="text-[11px] font-semibold uppercase tracking-wider text-slate-400 mb-2">Clues Extracted in Chat ({detail?.indicators?.length || 0})</h4>
            <div className="space-y-2">
              {(detail?.indicators || []).map((i: any) => (
                <div key={i.id} className="bg-slate-950/70 border border-slate-800 rounded-lg p-2.5 text-xs">
                  <div className="flex items-center justify-between gap-2 mb-0.5">
                    <span className="text-[10px] font-mono uppercase text-sky-400">{i.category}</span>
                    <span className={`text-[9px] px-1.5 py-0.5 rounded border uppercase ${statusBadgeClass(i.classification)}`}>{i.classification}</span>
                  </div>
                  <div className="font-mono text-white break-all">{i.corrected_value || i.value}</div>
                  <div className="text-[10px] text-slate-500 mt-1">Source msg: {i.source_message_id.slice(0, 8)} · Conf: {Math.round(i.confidence * 100)}%</div>
                </div>
              ))}
            </div>
          </div>
        </div>
      </div>
    </div>
  )
}
