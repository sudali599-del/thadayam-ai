import React, { useEffect, useState } from 'react'
import { RefreshCw, Send, Plug, AlertCircle, Globe, ShieldAlert, CheckCircle2 } from 'lucide-react'
import { api, apiUrl, statusBadgeClass, platformLabel, fmtTime } from '../lib/api'

export default function ConnectorsPage({ user }: { user: any }) {
  const [connectors, setConnectors] = useState<any[]>([])
  const [cases, setCases] = useState<any[]>([])
  const [interactions, setInteractions] = useState<any[]>([])
  const [busy, setBusy] = useState(false)
  const [toast, setToast] = useState('')
  const [credModal, setCredModal] = useState<any>(null)
  const [credFields, setCredFields] = useState<Record<string, string>>({})

  // Test Harness Simulator state
  const [sim, setSim] = useState({
    case_id: '',
    platform: 'telegram',
    remote_account_id: '@demo_tester_02',
    remote_display_name: 'Demo Tester (Tanglish)',
    content: 'Vanakkam bro, daily job task iruku. Registration fee Rs 1000 anupunga demo.hrpay@okaxis ku!',
    qr_text: '',
    auto_reply_if_approved: false,
  })

  // E-Commerce Adaptive Agent state
  const [ecomUrl, setEcomUrl] = useState('http://127.0.0.1:8100/site-a')
  const [ecomMsg, setEcomMsg] = useState('Hello, could you share the GST invoice, refund policy, and official payment handle for this deal?')

  function load() {
    api('/api/connectors').then((d) => setConnectors(d.items)).catch(() => {})
    api('/api/cases').then((d) => {
      setCases(d.items)
      if (!sim.case_id && d.items.length > 0) setSim((s) => ({ ...s, case_id: d.items[0].id }))
    }).catch(() => {})
    api('/api/connectors/ecommerce/interactions').then((d) => setInteractions(d.items)).catch(() => {})
  }
  useEffect(load, [])

  async function healthCheck(id: string) {
    setBusy(true)
    setToast('')
    try {
      const r = await api(`/api/connectors/${id}/check`, { method: 'POST' })
      setToast(`Health check: ${r.platform} → ${r.status}${r.last_error ? ` (${r.last_error})` : ''}`)
      load()
    } catch (err: any) {
      setToast(`Error: ${err.message}`)
    } finally {
      setBusy(false)
    }
  }

  async function sendSimulated(e: React.FormEvent) {
    e.preventDefault()
    setBusy(true)
    setToast('')
    try {
      const r = await api('/api/connectors/test-harness/incoming', {
        method: 'POST',
        body: JSON.stringify(sim),
      })
      setToast(`Test message ingested (${r.pipeline.orchestrator}): ${r.pipeline.extracted_count} new clues, ${r.pipeline.new_correlation_ids.length} new cross-platform lead(s).`)
      load()
    } catch (err: any) {
      setToast(`Error: ${err.message}`)
    } finally {
      setBusy(false)
    }
  }

  async function runEcomAgent(targetUrl?: string) {
    const url = targetUrl || ecomUrl
    setEcomUrl(url)
    setBusy(true)
    setToast('')
    try {
      const r = await api('/api/connectors/ecommerce/engage', {
        method: 'POST',
        body: JSON.stringify({ case_id: sim.case_id || undefined, url, inquiry_message: ecomMsg }),
      })
      setToast(`E-Commerce Agent (${r.result.engine}): status=${r.result.status} — ${r.result.action_taken}`)
      load()
    } catch (err: any) {
      setToast(`Error: ${err.message}`)
    } finally {
      setBusy(false)
    }
  }

  async function saveCredentials(e: React.FormEvent) {
    e.preventDefault()
    if (!credModal) return
    setBusy(true)
    setToast('')
    try {
      const r = await api(`/api/connectors/${credModal.id}/credentials`, {
        method: 'PUT',
        body: JSON.stringify({ credentials: credFields }),
      })
      setToast(`Saved encrypted credentials for ${credModal.display_name} → ${r.status}${r.last_error ? ` (${r.last_error})` : ' (Live polling active!)'}`)
      setCredModal(null)
      setCredFields({})
      load()
    } catch (err: any) {
      setToast(`Error: ${err.message}`)
    } finally {
      setBusy(false)
    }
  }

  const CRED_SCHEMA: Record<string, { key: string; label: string }[]> = {
    telegram: [{ key: 'bot_token', label: 'Telegram Bot Token (@BotFather)' }],
    whatsapp: [
      { key: 'access_token', label: 'Meta System User Access Token' },
      { key: 'phone_number_id', label: 'WhatsApp Phone Number ID' },
    ],
    messenger: [{ key: 'page_access_token', label: 'Facebook Page Access Token' }],
    instagram: [
      { key: 'access_token', label: 'Instagram Graph Access Token' },
      { key: 'business_account_id', label: 'Instagram Business Account ID' },
    ],
    x: [{ key: 'bearer_token', label: 'X API v2 Bearer Token' }],
  }

  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-lg font-semibold text-white">Platform Connectors &amp; Adaptive E-Commerce Agent</h2>
        <p className="text-xs text-slate-400">
          Standardized connector architecture (Section B(n)). Missing credentials and pending Meta/X approvals are reported honestly — never falsely marked operational.
        </p>
      </div>

      {toast && (
        <div className="rounded-lg bg-sky-500/10 border border-sky-500/30 text-sky-200 text-xs px-4 py-2.5 flex items-center justify-between">
          <span>{toast}</span>
          <button onClick={() => setToast('')} className="text-sky-400 hover:text-white text-[11px]">Dismiss</button>
        </div>
      )}

      {/* Connectors Grid */}
      <div className="grid md:grid-cols-2 lg:grid-cols-3 gap-4">
        {connectors.map((c) => (
          <div key={c.id} className="bg-slate-900 border border-slate-800 rounded-xl p-4 flex flex-col gap-3">
            <div className="flex items-start justify-between gap-2">
              <div className="flex items-center gap-2">
                <Plug className="w-4 h-4 text-sky-400" />
                <div>
                  <div className="text-sm font-semibold text-white">{c.display_name}</div>
                  <div className="text-[11px] text-slate-500 font-mono">{c.account_identifier}</div>
                </div>
              </div>
              <span className={`text-[10px] font-medium px-2 py-0.5 rounded-full border shrink-0 ${statusBadgeClass(c.status)}`}>
                {c.status}
              </span>
            </div>

            {c.is_simulated && (
              <div className="text-[10px] bg-amber-500/10 border border-amber-500/25 text-amber-200 rounded px-2 py-1">
                Simulated test environment — NOT a live external integration.
              </div>
            )}

            {c.last_error && (
              <div className="text-[11px] text-rose-300/90 bg-rose-500/10 border border-rose-500/20 rounded-lg p-2 flex gap-1.5">
                <AlertCircle className="w-3.5 h-3.5 shrink-0 mt-0.5" />
                <span>{c.last_error}</span>
              </div>
            )}

            <div className="flex flex-wrap gap-1">
              {Object.entries(c.capabilities || {}).map(([k, v]: [string, any]) => (
                <span key={k} className={`text-[9px] px-1.5 py-0.5 rounded border ${v ? 'bg-emerald-500/10 text-emerald-300 border-emerald-500/20' : 'bg-slate-950 text-slate-500 border-slate-800'}`}>
                  {k.replace(/_/g, ' ')}
                </span>
              ))}
            </div>

            {c.outstanding_requirements?.length > 0 && (
              <ul className="text-[10px] text-slate-400 list-disc pl-4 space-y-0.5 mt-auto">
                {c.outstanding_requirements.slice(0, 2).map((req: string, idx: number) => (
                  <li key={idx}>{req}</li>
                ))}
              </ul>
            )}

            <div className="flex items-center justify-between pt-2 border-t border-slate-800 gap-2">
              <span className="text-[10px] text-slate-500 font-mono truncate">Webhook: /api/connectors/webhooks/{c.platform}</span>
              <div className="flex items-center gap-2 shrink-0">
                {user.role === 'admin' && CRED_SCHEMA[c.platform] && (
                  <button onClick={() => { setCredModal(c); setCredFields({}) }} className="text-[11px] bg-sky-600/20 border border-sky-500/30 text-sky-300 hover:bg-sky-600/40 px-2 py-0.5 rounded">
                    Connect Live
                  </button>
                )}
                {['admin', 'investigator'].includes(user.role) && (
                  <button disabled={busy} onClick={() => healthCheck(c.id)} className="text-[11px] text-sky-400 hover:text-sky-200 flex items-center gap-1">
                    <RefreshCw className="w-3 h-3" /> Check
                  </button>
                )}
              </div>
            </div>
          </div>
        ))}
      </div>

      <div className="grid lg:grid-cols-2 gap-6">
        {/* Adaptive E-Commerce Agent Lab */}
        <div className="bg-slate-900 border border-slate-800 rounded-xl p-5 space-y-4">
          <div>
            <h3 className="text-sm font-semibold text-white flex items-center gap-2">
              <Globe className="w-4 h-4 text-teal-400" /> Adaptive E-Commerce Website Agent Lab
            </h3>
            <p className="text-xs text-slate-400 mt-0.5">
              Demonstrates layout-independent navigation on two differently structured authorized test sites, plus automatic halt on CAPTCHA/auth walls.
            </p>
          </div>
          <div className="flex flex-wrap gap-2">
            <button onClick={() => runEcomAgent('http://127.0.0.1:8100/site-a')} disabled={busy} className="text-xs bg-teal-600 hover:bg-teal-500 text-white px-3 py-1.5 rounded-lg font-medium">
              Run on Site A (QuickDeals Mart)
            </button>
            <button onClick={() => runEcomAgent('http://127.0.0.1:8100/site-b')} disabled={busy} className="text-xs bg-sky-600 hover:bg-sky-500 text-white px-3 py-1.5 rounded-lg font-medium">
              Run on Site B (NovaBazaar Direct)
            </button>
            <button onClick={() => runEcomAgent('http://127.0.0.1:8100/site-b/protected-demo')} disabled={busy} className="text-xs bg-rose-600/80 hover:bg-rose-600 text-white px-3 py-1.5 rounded-lg font-medium flex items-center gap-1">
              <ShieldAlert className="w-3.5 h-3.5" /> Test CAPTCHA Stop
            </button>
          </div>
          <div className="space-y-2 text-xs">
            <input value={ecomUrl} onChange={(e) => setEcomUrl(e.target.value)} className="w-full bg-slate-950 border border-slate-700 rounded-lg px-3 py-2 text-white font-mono" />
            <textarea rows={2} value={ecomMsg} onChange={(e) => setEcomMsg(e.target.value)} className="w-full bg-slate-950 border border-slate-700 rounded-lg px-3 py-2 text-white" />
            <button disabled={busy} onClick={() => runEcomAgent()} className="bg-slate-800 hover:bg-slate-700 text-white px-4 py-1.5 rounded-lg font-medium">Launch Against URL</button>
          </div>

          <div className="space-y-2 max-h-64 overflow-y-auto">
            {interactions.map((w) => (
              <div key={w.id} className="bg-slate-950 border border-slate-800 rounded-lg p-3 text-xs space-y-1">
                <div className="flex items-center justify-between gap-2">
                  <span className="font-semibold text-slate-200 truncate">{w.site_label}</span>
                  <span className={`text-[10px] px-2 py-0.5 rounded-full border ${statusBadgeClass(w.status)}`}>{w.status}</span>
                </div>
                <div className="text-[10px] text-slate-500 font-mono truncate">{w.url} · {fmtTime(w.timestamp)}</div>
                <p className="text-[11px] text-slate-300">{w.action_taken}</p>
                {w.blocked_reason && <p className="text-[11px] text-rose-300">{w.blocked_reason}</p>}
                {w.reply_received && <p className="text-[11px] text-emerald-300 bg-emerald-500/10 rounded p-2">{w.reply_received}</p>}
                {w.screenshot_url && <a href={apiUrl(w.screenshot_url)} target="_blank" rel="noreferrer" className="text-[10px] text-sky-400 underline">View evidence screenshot</a>}
              </div>
            ))}
          </div>
        </div>

        {/* Authorized Test Harness Simulator */}
        <div className="bg-slate-900 border border-slate-800 rounded-xl p-5 space-y-4">
          <div>
            <h3 className="text-sm font-semibold text-white flex items-center gap-2">
              <CheckCircle2 className="w-4 h-4 text-amber-400" /> Test Harness: Inject Incoming Message (Simulated)
            </h3>
            <p className="text-xs text-slate-400 mt-0.5">
              For hackathon testing &amp; demos — triggers the real LangGraph pipeline (English / Tamil / Tanglish + QR payload) and flags conversations as <span className="text-amber-300">is_simulated=true</span>.
            </p>
          </div>
          <form onSubmit={sendSimulated} className="space-y-3 text-xs">
            <div className="grid grid-cols-2 gap-3">
              <div>
                <label className="block text-slate-400 mb-1">Target Case</label>
                <select value={sim.case_id} onChange={(e) => setSim({ ...sim, case_id: e.target.value })} className="w-full bg-slate-950 border border-slate-700 rounded-lg px-2.5 py-2 text-white">
                  {cases.map((c) => <option key={c.id} value={c.id}>{c.case_ref}</option>)}
                </select>
              </div>
              <div>
                <label className="block text-slate-400 mb-1">Platform Label</label>
                <select value={sim.platform} onChange={(e) => setSim({ ...sim, platform: e.target.value })} className="w-full bg-slate-950 border border-slate-700 rounded-lg px-2.5 py-2 text-white">
                  {['telegram', 'instagram', 'whatsapp', 'messenger', 'x', 'test_harness'].map((p) => (
                    <option key={p} value={p}>{platformLabel(p)}</option>
                  ))}
                </select>
              </div>
              <div>
                <label className="block text-slate-400 mb-1">Test Account Handle</label>
                <input value={sim.remote_account_id} onChange={(e) => setSim({ ...sim, remote_account_id: e.target.value })} className="w-full bg-slate-950 border border-slate-700 rounded-lg px-2.5 py-2 text-white" />
              </div>
              <div>
                <label className="block text-slate-400 mb-1">Display Name</label>
                <input value={sim.remote_display_name} onChange={(e) => setSim({ ...sim, remote_display_name: e.target.value })} className="w-full bg-slate-950 border border-slate-700 rounded-lg px-2.5 py-2 text-white" />
              </div>
            </div>
            <div>
              <label className="block text-slate-400 mb-1">Incoming Message (EN / தமிழ் / Tanglish)</label>
              <textarea rows={3} value={sim.content} onChange={(e) => setSim({ ...sim, content: e.target.value })} className="w-full bg-slate-950 border border-slate-700 rounded-lg px-3 py-2 text-white" />
            </div>
            <div>
              <label className="block text-slate-400 mb-1">Optional QR Decoded Payload (e.g. upi://pay?pa=demo.qr@ybl)</label>
              <input value={sim.qr_text} onChange={(e) => setSim({ ...sim, qr_text: e.target.value })} className="w-full bg-slate-950 border border-slate-700 rounded-lg px-3 py-2 text-white font-mono" />
            </div>
            <button disabled={busy || !sim.case_id} type="submit" className="w-full bg-amber-600 hover:bg-amber-500 text-white font-semibold py-2 rounded-lg flex items-center justify-center gap-1.5">
              <Send className="w-3.5 h-3.5" /> Ingest Test Message &amp; Run Multi-Agent Pipeline
            </button>
          </form>
        </div>
      </div>

      {credModal && (
        <div className="fixed inset-0 bg-black/75 z-50 flex items-center justify-center p-4">
          <form onSubmit={saveCredentials} className="bg-slate-900 border border-slate-700 rounded-2xl w-full max-w-md p-6 space-y-4 text-xs">
            <div>
              <h3 className="text-base font-semibold text-white">Connect Live {credModal.display_name}</h3>
              <p className="text-slate-400 mt-1">Credentials are encrypted with AES-256-GCM at rest. Never logged in plaintext.</p>
            </div>
            {(CRED_SCHEMA[credModal.platform] || []).map((f) => (
              <div key={f.key}>
                <label className="block text-slate-300 mb-1">{f.label}</label>
                <input
                  type="password"
                  required
                  value={credFields[f.key] || ''}
                  onChange={(e) => setCredFields({ ...credFields, [f.key]: e.target.value })}
                  className="w-full bg-slate-950 border border-slate-700 rounded-lg px-3 py-2 text-white font-mono"
                />
              </div>
            ))}
            {credModal.platform === 'telegram' && (
              <div className="text-[11px] text-emerald-200 bg-emerald-500/10 border border-emerald-500/25 rounded-lg p-2.5">
                No ngrok needed! Once saved, Thadayam AI polls Telegram automatically every ~2 seconds and streams real messages straight into the dashboard via WebSocket.
              </div>
            )}
            <div className="flex justify-end gap-2">
              <button type="button" onClick={() => setCredModal(null)} className="px-4 py-2 rounded-lg border border-slate-700 text-slate-300">Cancel</button>
              <button disabled={busy} type="submit" className="px-4 py-2 rounded-lg bg-sky-600 hover:bg-sky-500 text-white font-semibold">Encrypt &amp; Connect Live</button>
            </div>
          </form>
        </div>
      )}
    </div>
  )
}
