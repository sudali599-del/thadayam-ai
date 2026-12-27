import React, { useEffect, useState } from 'react'
import { FileDown, ShieldCheck, Hash, Download, CheckCircle2 } from 'lucide-react'
import { api, apiUrl, statusBadgeClass, fmtTime } from '../lib/api'

export default function EvidenceReportsPage({ user }: { user: any }) {
  const [cases, setCases] = useState<any[]>([])
  const [caseId, setCaseId] = useState('')
  const [exportsList, setExportsList] = useState<any[]>([])
  const [audits, setAudits] = useState<any[]>([])
  const [chainStatus, setChainStatus] = useState<any>(null)
  const [evVerify, setEvVerify] = useState<any>(null)
  const [busy, setBusy] = useState(false)
  const [msg, setMsg] = useState('')

  function load() {
    api('/api/cases').then((d) => {
      setCases(d.items)
      if (!caseId && d.items.length > 0) setCaseId(d.items[0].id)
    }).catch(() => {})
    api('/api/evidence/exports').then((d) => setExportsList(d.items)).catch(() => {})
    api('/api/evidence/audit-logs?limit=40').then((d) => setAudits(d.items)).catch(() => {})
  }
  useEffect(load, [])

  useEffect(() => {
    if (caseId) api(`/api/evidence/verify/${caseId}`).then(setEvVerify).catch(() => {})
  }, [caseId])

  async function verifyChain() {
    const r = await api('/api/evidence/audit-logs/verify-chain')
    setChainStatus(r)
  }

  async function exportReport(fmt: string) {
    if (!caseId) return
    setBusy(true)
    setMsg('')
    try {
      const r = await api(`/api/evidence/reports/${caseId}/${fmt}`, { method: 'POST' })
      setMsg(`Generated ${r.filename} · SHA-256: ${r.sha256_hash.slice(0, 18)}...`)
      load()
    } catch (err: any) {
      setMsg(`Error: ${err.message}`)
    } finally {
      setBusy(false)
    }
  }

  async function verifyFile(id: string) {
    const r = await api(`/api/evidence/exports/${id}/verify-hash`)
    setMsg(`${r.filename}: ${r.intact ? 'SHA-256 INTACT ✓' : 'HASH MISMATCH ✗'} (${r.actual_sha256.slice(0, 16)}...)`)
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <h2 className="text-lg font-semibold text-white">Evidence Preservation, Audit Chain &amp; Reports</h2>
          <p className="text-xs text-slate-400">Original records are preserved immutably with SHA-256 hashing and tamper-evident audit logs. Export PDF, CSV, XLSX, or JSON bundles.</p>
        </div>
        <button onClick={verifyChain} className="bg-emerald-600/80 hover:bg-emerald-600 text-white text-xs font-semibold px-3.5 py-2 rounded-lg flex items-center gap-1.5">
          <ShieldCheck className="w-4 h-4" /> Verify Audit Hash Chain
        </button>
      </div>

      {msg && <div className="text-xs bg-sky-500/10 border border-sky-500/30 text-sky-200 px-4 py-2.5 rounded-lg">{msg}</div>}

      {chainStatus && (
        <div className={`text-xs rounded-lg p-3 border flex items-center gap-2 ${chainStatus.valid ? 'bg-emerald-500/10 border-emerald-500/30 text-emerald-200' : 'bg-rose-500/10 border-rose-500/30 text-rose-200'}`}>
          <CheckCircle2 className="w-4 h-4" />
          <span>Audit Chain {chainStatus.valid ? 'INTACT' : 'BROKEN'} · {chainStatus.total_entries} chained entries · Head Hash: <span className="font-mono">{chainStatus.head_hash.slice(0, 20)}...</span></span>
        </div>
      )}

      {/* Export Controls */}
      <div className="bg-slate-900 border border-slate-800 rounded-xl p-5 space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-3">
            <label className="text-xs text-slate-400">Select Case:</label>
            <select value={caseId} onChange={(e) => setCaseId(e.target.value)} className="bg-slate-950 border border-slate-700 rounded-lg px-3 py-1.5 text-xs text-white">
              {cases.map((c) => <option key={c.id} value={c.id}>{c.case_ref} — {c.title}</option>)}
            </select>
          </div>
          {evVerify && (
            <span className={`text-[11px] px-2.5 py-1 rounded-full border ${statusBadgeClass(evVerify.integrity_valid ? 'valid' : 'error')}`}>
              Evidence Integrity: {evVerify.integrity_valid ? 'VALID' : 'CHECK'} · Link Rate {evVerify.evidence_link_rate_pct}%
            </span>
          )}
        </div>

        {['admin', 'investigator', 'reviewer'].includes(user.role) && (
          <div className="flex flex-wrap gap-2.5">
            {[
              { id: 'pdf', label: 'Export PDF Report', color: 'bg-sky-600 hover:bg-sky-500' },
              { id: 'xlsx', label: 'Export XLSX Workbook', color: 'bg-emerald-600 hover:bg-emerald-500' },
              { id: 'csv', label: 'Export CSV Indicators', color: 'bg-teal-600 hover:bg-teal-500' },
              { id: 'json_bundle', label: 'Export JSON Evidence Bundle', color: 'bg-indigo-600 hover:bg-indigo-500' },
            ].map((btn) => (
              <button key={btn.id} disabled={busy || !caseId} onClick={() => exportReport(btn.id)} className={`${btn.color} disabled:opacity-50 text-white text-xs font-semibold px-4 py-2 rounded-lg flex items-center gap-1.5`}>
                <FileDown className="w-3.5 h-3.5" /> {btn.label}
              </button>
            ))}
          </div>
        )}
      </div>

      {/* Exports Ledger */}
      <div className="bg-slate-900 border border-slate-800 rounded-xl overflow-x-auto">
        <div className="p-4 border-b border-slate-800 text-sm font-semibold text-white">Exported Evidence Artifacts ({exportsList.length})</div>
        <table className="w-full text-xs text-left">
          <thead className="bg-slate-950 text-slate-400 uppercase text-[10px]">
            <tr>
              <th className="py-2.5 px-4">File</th>
              <th className="py-2.5 px-3">Type</th>
              <th className="py-2.5 px-3">SHA-256 Digest</th>
              <th className="py-2.5 px-3">Exported</th>
              <th className="py-2.5 px-4 text-right">Actions</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-800/70">
            {exportsList.map((e) => (
              <tr key={e.id} className="hover:bg-slate-800/30">
                <td className="py-2.5 px-4 font-mono text-white">{e.filename}</td>
                <td className="py-2.5 px-3 uppercase text-sky-400">{e.export_type}</td>
                <td className="py-2.5 px-3 font-mono text-slate-400">{e.sha256_hash.slice(0, 22)}...</td>
                <td className="py-2.5 px-3 text-slate-400">{fmtTime(e.exported_at)} · {e.exported_by}</td>
                <td className="py-2.5 px-4 text-right whitespace-nowrap">
                  <button onClick={() => verifyFile(e.id)} className="text-emerald-400 hover:text-emerald-200 mr-3">Verify</button>
                  <a href={apiUrl(e.download_url)} className="inline-flex items-center gap-1 text-sky-400 hover:text-sky-200"><Download className="w-3.5 h-3.5" /> Download</a>
                </td>
              </tr>
            ))}
            {exportsList.length === 0 && (
              <tr><td colSpan={5} className="py-6 text-center text-slate-500">No reports exported yet — click an export button above.</td></tr>
            )}
          </tbody>
        </table>
      </div>

      {/* Audit Log */}
      <div className="bg-slate-900 border border-slate-800 rounded-xl overflow-x-auto">
        <div className="p-4 border-b border-slate-800 text-sm font-semibold text-white flex items-center gap-2">
          <Hash className="w-4 h-4 text-sky-400" /> Chain-of-Custody Audit Trail (Recent 40)
        </div>
        <table className="w-full text-[11px] text-left">
          <thead className="bg-slate-950 text-slate-400 uppercase text-[10px]">
            <tr>
              <th className="py-2 px-4">Time</th>
              <th className="py-2 px-3">Actor / Role</th>
              <th className="py-2 px-3">Action</th>
              <th className="py-2 px-3">Resource</th>
              <th className="py-2 px-4">Entry Hash</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-800/70">
            {audits.map((a) => (
              <tr key={a.id} className="hover:bg-slate-800/30">
                <td className="py-2 px-4 text-slate-400 whitespace-nowrap">{fmtTime(a.timestamp)}</td>
                <td className="py-2 px-3 text-slate-200">{a.actor} <span className="text-slate-500">({a.actor_role})</span></td>
                <td className="py-2 px-3 font-mono text-sky-300">{a.action}</td>
                <td className="py-2 px-3 text-slate-400">{a.resource_type}</td>
                <td className="py-2 px-4 font-mono text-slate-500">{a.entry_hash.slice(0, 14)}...</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  )
}
