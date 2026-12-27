import React, { useEffect, useState } from 'react'
import { Bell, Lock, CheckCircle2, Cpu } from 'lucide-react'
import { api, fmtTime } from '../lib/api'

export default function AlertsSecurityPage({ user }: { user: any }) {
  const [alerts, setAlerts] = useState<any[]>([])
  const [status, setStatus] = useState<any>(null)
  const [mfaSetup, setMfaSetup] = useState<any>(null)
  const [mfaCode, setMfaCode] = useState('')
  const [mfaMsg, setMfaMsg] = useState('')

  function load() {
    api('/api/alerts').then((d) => setAlerts(d.items)).catch(() => {})
    api('/api/system/status').then(setStatus).catch(() => {})
  }
  useEffect(load, [])

  async function markAll() {
    await api('/api/alerts/mark-all-read', { method: 'POST' })
    load()
  }

  async function startMfa() {
    const d = await api('/api/auth/mfa/setup', { method: 'POST' })
    setMfaSetup(d)
    setMfaMsg('')
  }

  async function verifyMfa(e: React.FormEvent) {
    e.preventDefault()
    try {
      await api('/api/auth/mfa/verify', { method: 'POST', body: JSON.stringify({ code: mfaCode }) })
      setMfaMsg('MFA enabled on your account!')
      setMfaSetup(null)
    } catch (err: any) {
      setMfaMsg(`Error: ${err.message}`)
    }
  }

  return (
    <div className="grid lg:grid-cols-12 gap-6">
      {/* Real-Time Alerts */}
      <div className="lg:col-span-7 bg-slate-900 border border-slate-800 rounded-xl p-5 space-y-4">
        <div className="flex items-center justify-between">
          <h2 className="text-sm font-semibold text-white flex items-center gap-2"><Bell className="w-4 h-4 text-amber-400" /> Real-Time Intelligence Alerts ({alerts.length})</h2>
          <button onClick={markAll} className="text-xs text-sky-400 hover:underline">Mark all read</button>
        </div>
        <div className="space-y-2.5 max-h-[620px] overflow-y-auto">
          {alerts.map((a) => (
            <div key={a.id} className={`rounded-lg border p-3 text-xs ${a.is_read ? 'bg-slate-950/40 border-slate-800/70 opacity-75' : 'bg-slate-950 border-slate-700'}`}>
              <div className="flex items-center justify-between gap-2 mb-0.5">
                <span className="font-semibold text-white">{a.title}</span>
                <span className="text-[10px] text-slate-500">{fmtTime(a.created_at)}</span>
              </div>
              <p className="text-slate-400 text-[11px]">{a.description}</p>
            </div>
          ))}
        </div>
      </div>

      {/* Security, Privacy & Local LLM Status */}
      <div className="lg:col-span-5 space-y-5">
        <div className="bg-slate-900 border border-slate-800 rounded-xl p-5 space-y-3 text-xs">
          <h3 className="text-sm font-semibold text-white flex items-center gap-2"><Cpu className="w-4 h-4 text-teal-400" /> System Privacy &amp; Local LLM Status</h3>
          {status && (
            <div className="space-y-2 text-[11px]">
              <div className="flex justify-between gap-2"><span className="text-slate-500">Database Backend</span><span className="font-mono text-slate-200">{status.database_backend}</span></div>
              <div className="flex justify-between gap-2"><span className="text-slate-500">Encryption at Rest</span><span className="text-emerald-300">{status.encryption_at_rest}</span></div>
              <div className="flex justify-between gap-2"><span className="text-slate-500">Evidence Integrity</span><span className="text-emerald-300">{status.evidence_hashing}</span></div>
              <div className="flex justify-between gap-2"><span className="text-slate-500">Third-Party AI Data Transfer</span><span className="text-amber-300">{status.allow_third_party_ai ? 'Allowed' : 'BLOCKED (Local-Only)'}</span></div>
              <div className="flex justify-between gap-2"><span className="text-slate-500">Allowed E-Commerce Domains</span><span className="font-mono text-sky-300">{status.allowed_ecommerce_domains?.join(', ')}</span></div>
              <div className="flex justify-between gap-2"><span className="text-slate-500">Data Retention Window</span><span className="text-slate-200">{status.data_retention_days} days</span></div>
              <div className="pt-2 border-t border-slate-800">
                <div className="flex justify-between gap-2 mb-1">
                  <span className="text-slate-500">Local Ollama LLM</span>
                  <span className={status.ollama?.available ? 'text-emerald-400' : 'text-amber-300'}>
                    {status.ollama?.available ? `Connected (${status.ollama.configured_model})` : 'Fallback Engine Active'}
                  </span>
                </div>
                {status.ollama?.note && <p className="text-[10px] text-slate-500">{status.ollama.note}</p>}
              </div>
            </div>
          )}
        </div>

        <div className="bg-slate-900 border border-slate-800 rounded-xl p-5 space-y-3 text-xs">
          <h3 className="text-sm font-semibold text-white flex items-center gap-2"><Lock className="w-4 h-4 text-sky-400" /> Account Security &amp; MFA (TOTP)</h3>
          <div className="text-slate-400">Signed in as <strong className="text-white">{user.full_name}</strong> · Role: <span className="uppercase text-sky-400">{user.role}</span></div>
          {!mfaSetup ? (
            <button onClick={startMfa} className="bg-slate-800 hover:bg-slate-700 text-white px-3.5 py-2 rounded-lg font-medium">
              Configure TOTP Authenticator MFA
            </button>
          ) : (
            <form onSubmit={verifyMfa} className="space-y-2">
              <div className="bg-slate-950 border border-slate-700 rounded p-2 font-mono text-[10px] text-amber-300 break-all">Secret: {mfaSetup.secret}</div>
              <input value={mfaCode} onChange={(e) => setMfaCode(e.target.value)} placeholder="Enter 6-digit code" className="w-full bg-slate-950 border border-slate-700 rounded px-3 py-1.5 text-white" required />
              <button type="submit" className="bg-sky-600 text-white px-3 py-1.5 rounded font-semibold">Verify &amp; Enable MFA</button>
            </form>
          )}
          {mfaMsg && <div className="text-[11px] text-emerald-300 flex items-center gap-1"><CheckCircle2 className="w-3.5 h-3.5" /> {mfaMsg}</div>}
        </div>

        {user.role === 'admin' && (
          <div className="bg-slate-900 border border-rose-500/30 rounded-xl p-5 space-y-3 text-xs">
            <h3 className="text-sm font-semibold text-white">Real-Time Clean Mode</h3>
            <p className="text-slate-400 text-[11px]">Wipe seeded demo cases, messages, indicators, and correlations so only real live connected accounts populate the dashboard.</p>
            <button
              onClick={async () => {
                if (!confirm('Clear all current cases and demo records to start fresh in real-time mode?')) return
                await api('/api/system/clear-demo-data', { method: 'POST' })
                load()
                setMfaMsg('Demo data cleared! Ready for real live conversations.')
              }}
              className="bg-rose-600/80 hover:bg-rose-600 text-white px-3.5 py-2 rounded-lg font-semibold"
            >
              Clear Demo Data &amp; Start Fresh
            </button>
          </div>
        )}
      </div>
    </div>
  )
}
