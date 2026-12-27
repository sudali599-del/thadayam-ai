import React, { useEffect, useState } from 'react'
import { Play, BarChart3 } from 'lucide-react'
import { BarChart, Bar, XAxis, YAxis, Tooltip, ResponsiveContainer, Legend } from 'recharts'
import { api, fmtTime } from '../lib/api'

export default function EvaluationPage({ user }: { user: any }) {
  const [runs, setRuns] = useState<any[]>([])
  const [busy, setBusy] = useState(false)

  function load() {
    api('/api/evaluation/runs').then((d) => setRuns(d.items)).catch(() => {})
  }
  useEffect(load, [])

  async function runBench() {
    setBusy(true)
    try {
      await api('/api/evaluation/run', {
        method: 'POST',
        body: JSON.stringify({ run_name: `Benchmark ${new Date().toLocaleTimeString()}` }),
      })
      load()
    } finally {
      setBusy(false)
    }
  }

  const latest = runs[0]
  const langData = latest
    ? Object.entries(latest.multilingual_metrics || {}).map(([lang, m]: [string, any]) => ({
        language: lang.toUpperCase(),
        scam_accuracy: m.scam_accuracy_pct,
        lang_detection: m.lang_detection_pct,
      }))
    : []

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between gap-4">
        <div>
          <h2 className="text-lg font-semibold text-white flex items-center gap-2">
            <BarChart3 className="w-5 h-5 text-sky-400" /> AI Performance, Accuracy &amp; Multilingual Testing
          </h2>
          <p className="text-xs text-slate-400">Evaluates extraction Precision/Recall/F1, scam classification accuracy, FP/FN rates, latency, and English/Tamil/Tanglish reliability on labelled test data.</p>
        </div>
        {['admin', 'investigator'].includes(user.role) && (
          <button disabled={busy} onClick={runBench} className="bg-sky-600 hover:bg-sky-500 text-white text-xs font-semibold px-4 py-2 rounded-lg flex items-center gap-1.5">
            <Play className="w-3.5 h-3.5" /> {busy ? 'Running...' : 'Run Evaluation Benchmark'}
          </button>
        )}
      </div>

      {latest && (
        <>
          <div className="grid grid-cols-2 lg:grid-cols-6 gap-3">
            {[
              { k: 'Extraction F1', v: `${latest.extraction_f1}%`, c: 'text-emerald-400' },
              { k: 'Precision / Recall', v: `${latest.extraction_precision}% / ${latest.extraction_recall}%`, c: 'text-sky-400' },
              { k: 'Scam Accuracy', v: `${latest.scam_accuracy}%`, c: 'text-teal-400' },
              { k: 'FP / FN Rate', v: `${latest.false_positive_rate}% / ${latest.false_negative_rate}%`, c: 'text-amber-400' },
              { k: 'Avg Latency', v: `${latest.avg_latency_ms} ms`, c: 'text-violet-400' },
              { k: 'Evidence Links', v: `${latest.evidence_verification_rate}%`, c: 'text-emerald-400' },
            ].map((m) => (
              <div key={m.k} className="bg-slate-900 border border-slate-800 rounded-xl p-3.5">
                <div className="text-[10px] uppercase text-slate-500">{m.k}</div>
                <div className={`text-lg font-bold mt-1 ${m.c}`}>{m.v}</div>
              </div>
            ))}
          </div>

          <div className="grid lg:grid-cols-2 gap-6">
            <div className="bg-slate-900 border border-slate-800 rounded-xl p-5">
              <h3 className="text-sm font-semibold text-white mb-4">Multilingual Performance (EN · TA · Tanglish)</h3>
              <div className="h-60">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={langData}>
                    <XAxis dataKey="language" stroke="#64748b" fontSize={11} />
                    <YAxis domain={[0, 100]} stroke="#64748b" fontSize={11} />
                    <Tooltip contentStyle={{ background: '#0f172a', border: '1px solid #334155', borderRadius: 8, fontSize: 12 }} />
                    <Legend wrapperStyle={{ fontSize: 11 }} />
                    <Bar dataKey="scam_accuracy" name="Scam Accuracy %" fill="#0ea5e9" radius={[4, 4, 0, 0]} />
                    <Bar dataKey="lang_detection" name="Lang Detection %" fill="#14b8a6" radius={[4, 4, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </div>

            <div className="bg-slate-900 border border-slate-800 rounded-xl p-5 overflow-x-auto">
              <h3 className="text-sm font-semibold text-white mb-3">Latest Run Sample Breakdown ({latest.dataset_size} samples)</h3>
              <table className="w-full text-[11px] text-left">
                <thead className="text-slate-400 uppercase text-[9px] border-b border-slate-800">
                  <tr>
                    <th className="py-1.5">ID</th>
                    <th className="py-1.5">Lang</th>
                    <th className="py-1.5">Predicted Category</th>
                    <th className="py-1.5">Match</th>
                    <th className="py-1.5 text-right">ms</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-800/70">
                  {(latest.sample_results || []).map((s: any) => (
                    <tr key={s.id}>
                      <td className="py-1.5 font-mono text-slate-400">{s.id}</td>
                      <td className="py-1.5 uppercase text-sky-300">{s.predicted_lang}</td>
                      <td className="py-1.5 text-slate-200">{s.predicted_category}</td>
                      <td className="py-1.5">{s.scam_correct ? <span className="text-emerald-400">PASS</span> : <span className="text-rose-400">FAIL</span>}</td>
                      <td className="py-1.5 text-right font-mono text-slate-500">{s.latency_ms}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>

          <div className="text-[11px] text-slate-500">Latest run: {latest.run_name} · Executed {fmtTime(latest.created_at)} by {latest.created_by}</div>
        </>
      )}
    </div>
  )
}
