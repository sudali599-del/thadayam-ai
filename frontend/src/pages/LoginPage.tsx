import React, { useState } from 'react'
import { Shield, Lock, User, AlertTriangle } from 'lucide-react'
import { api, setAuth } from '../lib/api'

interface Props {
  onLogin: (user: any) => void
}

export default function LoginPage({ onLogin }: Props) {
  const [username, setUsername] = useState('investigator')
  const [password, setPassword] = useState('Investigate@123')
  const [mfaCode, setMfaCode] = useState('')
  const [needMfa, setNeedMfa] = useState(false)
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(false)

  async function submit(e: React.FormEvent) {
    e.preventDefault()
    setError('')
    setLoading(true)
    try {
      const data = await api('/api/auth/login', {
        method: 'POST',
        body: JSON.stringify({ username, password, mfa_code: mfaCode || undefined }),
      })
      setAuth(data.access_token, data.user)
      onLogin(data.user)
    } catch (err: any) {
      if (err.message === 'MFA_REQUIRED') {
        setNeedMfa(true)
        setError('Enter the 6-digit TOTP code from your authenticator app.')
      } else {
        setError(err.message)
      }
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="min-h-screen bg-slate-950 flex items-center justify-center p-4 relative overflow-hidden">
      <div className="absolute inset-0 bg-[radial-gradient(ellipse_at_top,_rgba(14,165,233,0.16),_transparent_60%)]" />
      <div className="w-full max-w-md relative bg-slate-900/90 border border-slate-800 rounded-2xl shadow-2xl p-8 backdrop-blur">
        <div className="flex items-center gap-3 mb-6">
          <div className="w-12 h-12 rounded-xl bg-gradient-to-br from-sky-500 to-teal-500 flex items-center justify-center shadow-lg shadow-sky-900/40">
            <Shield className="w-7 h-7 text-white" />
          </div>
          <div>
            <h1 className="text-2xl font-bold tracking-tight text-white">Thadayam AI</h1>
            <p className="text-xs text-sky-400 font-medium">Agentic Honeypot · Tracing Cybercrime Leads</p>
          </div>
        </div>

        <div className="mb-5 rounded-lg bg-amber-500/10 border border-amber-500/25 p-3 text-xs text-amber-200 flex gap-2">
          <AlertTriangle className="w-4 h-4 shrink-0 mt-0.5 text-amber-400" />
          <span>Authorized hackathon environment using consenting test accounts only. RBAC-protected access &amp; SHA-256 audit logging active.</span>
        </div>

        {error && (
          <div className="mb-4 rounded-lg bg-rose-500/15 border border-rose-500/30 p-3 text-xs text-rose-200">
            {error}
          </div>
        )}

        <form onSubmit={submit} className="space-y-4">
          <div>
            <label className="block text-xs font-medium text-slate-300 mb-1.5">Username</label>
            <div className="relative">
              <User className="w-4 h-4 text-slate-500 absolute left-3 top-2.5" />
              <input
                value={username}
                onChange={(e) => setUsername(e.target.value)}
                className="w-full bg-slate-950 border border-slate-700 rounded-lg pl-9 pr-3 py-2 text-sm text-white focus:outline-none focus:border-sky-500"
                required
              />
            </div>
          </div>
          <div>
            <label className="block text-xs font-medium text-slate-300 mb-1.5">Password</label>
            <div className="relative">
              <Lock className="w-4 h-4 text-slate-500 absolute left-3 top-2.5" />
              <input
                type="password"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                className="w-full bg-slate-950 border border-slate-700 rounded-lg pl-9 pr-3 py-2 text-sm text-white focus:outline-none focus:border-sky-500"
                required
              />
            </div>
          </div>
          {needMfa && (
            <div>
              <label className="block text-xs font-medium text-slate-300 mb-1.5">MFA Code (TOTP)</label>
              <input
                value={mfaCode}
                onChange={(e) => setMfaCode(e.target.value)}
                placeholder="6-digit code"
                className="w-full bg-slate-950 border border-sky-500 rounded-lg px-3 py-2 text-sm text-white tracking-widest"
                required
              />
            </div>
          )}
          <button
            type="submit"
            disabled={loading}
            className="w-full bg-sky-600 hover:bg-sky-500 disabled:opacity-50 text-white font-semibold py-2.5 rounded-lg text-sm transition"
          >
            {loading ? 'Authenticating...' : 'Sign In to Command Center'}
          </button>
        </form>

        <div className="mt-6 pt-5 border-t border-slate-800">
          <p className="text-[11px] uppercase tracking-wider text-slate-500 mb-2">Demo RBAC Accounts</p>
          <div className="grid grid-cols-3 gap-2">
            {[
              { label: 'Investigator', u: 'investigator', p: 'Investigate@123' },
              { label: 'Admin', u: 'admin', p: 'Admin@123' },
              { label: 'Reviewer', u: 'reviewer', p: 'Review@123' },
            ].map((acc) => (
              <button
                key={acc.u}
                type="button"
                onClick={() => { setUsername(acc.u); setPassword(acc.p) }}
                className="text-xs py-1.5 rounded-md border border-slate-700 bg-slate-950 hover:border-sky-500/60 text-slate-300 transition"
              >
                {acc.label}
              </button>
            ))}
          </div>
          <p className="text-[11px] text-slate-500 mt-4 text-center">Team Yaazhi Techies · From Chat to Clarity</p>
        </div>
      </div>
    </div>
  )
}
