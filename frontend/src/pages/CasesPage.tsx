import React, { useEffect, useState } from 'react'
import { Plus, CheckCircle2, ShieldAlert, X } from 'lucide-react'
import { api, statusBadgeClass, fmtTime } from '../lib/api'

export default function CasesPage({ user }: { user: any }) {
  const [cases, setCases] = useState<any[]>([])
  const [showCreate, setShowCreate] = useState(false)
  const [error, setError] = useState('')
  const [form, setForm] = useState({
    case_ref: `CYB-2026-DEMO${Math.floor(100 + Math.random() * 899)}`,
    title: '',
    cybercrime_category: 'Fake Employment & Recruitment Scam',
    priority: 'high',
    suspect_username: '',
    suspect_phone: '',
    suspect_profile_url: '',
    website_url: 'http://127.0.0.1:8100/site-a',
    previous_references: '',
    background_info: '',
    engagement_objective: 'Identify disclosed UPI IDs, phone numbers, and website domains within approved limits.',
    max_turns: 10,
  })

  function load() {
    api('/api/cases').then((d) => setCases(d.items)).catch(() => {})
  }
  useEffect(load, [])

  async function createCase(e: React.FormEvent) {
    e.preventDefault()
    setError('')
    try {
      await api('/api/cases', {
        method: 'POST',
        body: JSON.stringify({
          ...form,
          selected_accounts: form.suspect_username ? [form.suspect_username] : [],
          permitted_scope: {
            max_turns_per_conversation: Number(form.max_turns),
            allow_autonomous_replies: false,
            allow_outbound_init: false,
            allowed_platforms: ['telegram', 'instagram', 'whatsapp', 'messenger', 'x', 'ecommerce', 'test_harness'],
            allowed_domains: ['127.0.0.1', 'localhost'],
            forbid_otp_password_solicitation: true,
            forbid_account_expansion: true,
            languages: ['en', 'ta', 'tanglish'],
          },
        }),
      })
      setShowCreate(false)
      load()
    } catch (err: any) {
      setError(err.message)
    }
  }

  async function approve(id: string) {
    try {
      await api(`/api/cases/${id}/approve`, { method: 'POST' })
      load()
    } catch (err: any) {
      setError(err.message)
    }
  }

  return (
    <div className="space-y-5">
      <div className="flex items-center justify-between gap-4">
        <div>
          <h2 className="text-lg font-semibold text-white">Case Management &amp; Engagement Scope</h2>
          <p className="text-xs text-slate-400">Open cases, define objectives &amp; limits, and approve authorized accounts before any conversation begins.</p>
        </div>
        {['admin', 'investigator'].includes(user.role) && (
          <button onClick={() => setShowCreate(true)} className="bg-sky-600 hover:bg-sky-500 text-white text-xs font-semibold px-4 py-2 rounded-lg flex items-center gap-1.5">
            <Plus className="w-4 h-4" /> New Case
          </button>
        )}
      </div>

      {error && <div className="bg-rose-500/15 border border-rose-500/30 text-rose-200 text-xs rounded-lg p-3">{error}</div>}

      <div className="grid gap-4">
        {cases.map((c) => (
          <div key={c.id} className="bg-slate-900 border border-slate-800 rounded-xl p-5">
            <div className="flex flex-wrap items-start justify-between gap-3 mb-3">
              <div>
                <div className="flex items-center gap-2 mb-1">
                  <span className="text-xs font-mono text-sky-400 bg-sky-500/10 px-2 py-0.5 rounded">{c.case_ref}</span>
                  <span className={`text-[10px] px-2 py-0.5 rounded-full border ${statusBadgeClass(c.status)}`}>{c.status}</span>
                  <span className={`text-[10px] px-2 py-0.5 rounded-full border ${statusBadgeClass(c.approval_status)}`}>Scope: {c.approval_status}</span>
                </div>
                <h3 className="text-base font-semibold text-white">{c.title}</h3>
                <p className="text-xs text-slate-400 mt-0.5">{c.cybercrime_category} · Priority: {c.priority.toUpperCase()}</p>
              </div>
              {c.approval_status !== 'approved' && ['admin', 'investigator'].includes(user.role) && (
                <button onClick={() => approve(c.id)} className="bg-emerald-600 hover:bg-emerald-500 text-white text-xs font-semibold px-3 py-1.5 rounded-lg flex items-center gap-1.5">
                  <CheckCircle2 className="w-3.5 h-3.5" /> Approve Scope
                </button>
              )}
            </div>

            <div className="grid md:grid-cols-3 gap-3 text-xs bg-slate-950/60 border border-slate-800 rounded-lg p-3.5 mb-3">
              <div>
                <span className="text-slate-500 block">Objective</span>
                <span className="text-slate-200">{c.engagement_objective}</span>
              </div>
              <div>
                <span className="text-slate-500 block">Lead Identifiers</span>
                <span className="text-slate-200 font-mono">{c.suspect_username || '—'} · {c.suspect_phone || '—'}</span>
                {c.website_url && <div className="text-sky-400 truncate">{c.website_url}</div>}
              </div>
              <div>
                <span className="text-slate-500 block">Limits &amp; Guardrails</span>
                <span className="text-slate-200">Max {c.permitted_scope?.max_turns_per_conversation || 10} turns · No OTP/Passwords · No Auto-Expansion</span>
              </div>
            </div>

            <div className="flex flex-wrap items-center gap-4 text-[11px] text-slate-400">
              <span>{c.conversation_count} conversations</span>
              <span>{c.indicator_count} indicators</span>
              <span>{c.correlation_count} correlation leads</span>
              <span>Approved by: {c.approved_by || 'Pending'}</span>
              <span>Retention: {c.data_retention_days} days</span>
              <span className="ml-auto">Created {fmtTime(c.created_at)}</span>
            </div>
          </div>
        ))}
      </div>

      {showCreate && (
        <div className="fixed inset-0 bg-black/70 z-50 flex items-center justify-center p-4">
          <div className="bg-slate-900 border border-slate-700 rounded-2xl w-full max-w-2xl max-h-[90vh] overflow-y-auto p-6">
            <div className="flex items-center justify-between mb-4">
              <h3 className="text-base font-semibold text-white">Create Investigation Case</h3>
              <button onClick={() => setShowCreate(false)} className="text-slate-400 hover:text-white"><X className="w-5 h-5" /></button>
            </div>
            <div className="mb-4 text-xs text-amber-200 bg-amber-500/10 border border-amber-500/25 rounded-lg p-2.5 flex gap-2">
              <ShieldAlert className="w-4 h-4 text-amber-400 shrink-0" />
              New cases start in <strong>pending_approval</strong>. An investigator must approve scope before engagements begin.
            </div>
            <form onSubmit={createCase} className="grid grid-cols-2 gap-3 text-xs">
              <div>
                <label className="block text-slate-400 mb-1">Case / Complaint Ref *</label>
                <input required value={form.case_ref} onChange={(e) => setForm({ ...form, case_ref: e.target.value })} className="w-full bg-slate-950 border border-slate-700 rounded-lg px-3 py-2 text-white" />
              </div>
              <div>
                <label className="block text-slate-400 mb-1">Suspected Cybercrime Category</label>
                <select value={form.cybercrime_category} onChange={(e) => setForm({ ...form, cybercrime_category: e.target.value })} className="w-full bg-slate-950 border border-slate-700 rounded-lg px-3 py-2 text-white">
                  <option>Fake Employment &amp; Recruitment Scam</option>
                  <option>Task-Based Scam</option>
                  <option>Online Investment &amp; Trading Fraud</option>
                  <option>Fraudulent E-Commerce Activity</option>
                  <option>Customer-Care Impersonation</option>
                  <option>Loan &amp; Financial-Service Fraud</option>
                </select>
              </div>
              <div className="col-span-2">
                <label className="block text-slate-400 mb-1">Case Title *</label>
                <input required placeholder="e.g. Fictional Telegram Recruitment Lead" value={form.title} onChange={(e) => setForm({ ...form, title: e.target.value })} className="w-full bg-slate-950 border border-slate-700 rounded-lg px-3 py-2 text-white" />
              </div>
              <div>
                <label className="block text-slate-400 mb-1">Suspect Username / Handle</label>
                <input value={form.suspect_username} onChange={(e) => setForm({ ...form, suspect_username: e.target.value })} placeholder="@handle" className="w-full bg-slate-950 border border-slate-700 rounded-lg px-3 py-2 text-white" />
              </div>
              <div>
                <label className="block text-slate-400 mb-1">Phone Number</label>
                <input value={form.suspect_phone} onChange={(e) => setForm({ ...form, suspect_phone: e.target.value })} placeholder="+91 ..." className="w-full bg-slate-950 border border-slate-700 rounded-lg px-3 py-2 text-white" />
              </div>
              <div>
                <label className="block text-slate-400 mb-1">Website URL (Authorized Test Only)</label>
                <input value={form.website_url} onChange={(e) => setForm({ ...form, website_url: e.target.value })} className="w-full bg-slate-950 border border-slate-700 rounded-lg px-3 py-2 text-white" />
              </div>
              <div>
                <label className="block text-slate-400 mb-1">Max AI Turns per Conversation</label>
                <input type="number" min={1} max={50} value={form.max_turns} onChange={(e) => setForm({ ...form, max_turns: Number(e.target.value) })} className="w-full bg-slate-950 border border-slate-700 rounded-lg px-3 py-2 text-white" />
              </div>
              <div className="col-span-2">
                <label className="block text-slate-400 mb-1">Engagement Objective</label>
                <textarea rows={2} value={form.engagement_objective} onChange={(e) => setForm({ ...form, engagement_objective: e.target.value })} className="w-full bg-slate-950 border border-slate-700 rounded-lg px-3 py-2 text-white" />
              </div>
              <div className="col-span-2">
                <label className="block text-slate-400 mb-1">Background Info / Previous Intelligence Refs</label>
                <textarea rows={2} value={form.background_info} onChange={(e) => setForm({ ...form, background_info: e.target.value })} className="w-full bg-slate-950 border border-slate-700 rounded-lg px-3 py-2 text-white" />
              </div>
              <div className="col-span-2 flex justify-end gap-2 pt-2">
                <button type="button" onClick={() => setShowCreate(false)} className="px-4 py-2 rounded-lg border border-slate-700 text-slate-300">Cancel</button>
                <button type="submit" className="px-4 py-2 rounded-lg bg-sky-600 hover:bg-sky-500 text-white font-semibold">Create Case</button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  )
}
