import React, { useEffect, useState } from 'react'
import {
  Shield, LayoutDashboard, Briefcase, MessageSquare, Plug, KeyRound,
  GitCompare, UserCheck, FileDown, BarChart3, Bell, LogOut, Menu, X,
} from 'lucide-react'
import { clearAuth, getStoredUser, getToken, wsBaseUrl } from './lib/api'
import LoginPage from './pages/LoginPage'
import OverviewPage from './pages/OverviewPage'
import CasesPage from './pages/CasesPage'
import ConversationsPage from './pages/ConversationsPage'
import ConnectorsPage from './pages/ConnectorsPage'
import IndicatorsPage from './pages/IndicatorsPage'
import CorrelationGraphPage from './pages/CorrelationGraphPage'
import ProfilesScamPage from './pages/ProfilesScamPage'
import EvidenceReportsPage from './pages/EvidenceReportsPage'
import EvaluationPage from './pages/EvaluationPage'
import AlertsSecurityPage from './pages/AlertsSecurityPage'

const NAV_ITEMS = [
  { id: 'overview', label: 'Dashboard Overview', icon: LayoutDashboard },
  { id: 'cases', label: 'Cases & Scope', icon: Briefcase },
  { id: 'conversations', label: 'Conversations & XAI', icon: MessageSquare },
  { id: 'connectors', label: 'Connectors & Web Agent', icon: Plug },
  { id: 'indicators', label: 'Extracted Clues', icon: KeyRound },
  { id: 'correlation', label: 'Correlation Graph', icon: GitCompare },
  { id: 'profiles', label: 'Profiles & Scam MO', icon: UserCheck },
  { id: 'evidence', label: 'Evidence & Reports', icon: FileDown },
  { id: 'evaluation', label: 'AI Evaluation', icon: BarChart3 },
  { id: 'alerts', label: 'Alerts & Security', icon: Bell },
]

export default function App() {
  const [user, setUser] = useState<any>(() => (getToken() ? getStoredUser() : null))
  const [tab, setTab] = useState('overview')
  const [mobileOpen, setMobileOpen] = useState(false)
  const [wsLive, setWsLive] = useState(false)
  const [liveToast, setLiveToast] = useState<string>('')
  const [refreshTick, setRefreshTick] = useState(0)

  useEffect(() => {
    if (!user) return
    const ws = new WebSocket(`${wsBaseUrl()}/ws/alerts`)
    ws.onopen = () => setWsLive(true)
    ws.onclose = () => setWsLive(false)
    ws.onerror = () => setWsLive(false)
    ws.onmessage = (ev) => {
      try {
        const data = JSON.parse(ev.data)
        setLiveToast(`LIVE ${data.platform?.toUpperCase() || 'ALERT'}: ${data.sender || ''} — ${data.preview || data.title || 'New event'}`)
        setRefreshTick((t) => t + 1)
        setTimeout(() => setLiveToast(''), 6000)
      } catch {
        /* ignore */
      }
    }
    return () => ws.close()
  }, [user])

  if (!user) {
    return <LoginPage onLogin={(u) => setUser(u)} />
  }

  function logout() {
    clearAuth()
    setUser(null)
  }

  const activeLabel = NAV_ITEMS.find((n) => n.id === tab)?.label || 'Dashboard'

  return (
    <div className="min-h-screen flex bg-slate-950 text-slate-100">
      {/* Sidebar */}
      <aside className={`fixed lg:static inset-y-0 left-0 z-40 w-64 bg-slate-900 border-r border-slate-800 flex flex-col transform transition-transform ${mobileOpen ? 'translate-x-0' : '-translate-x-full lg:translate-x-0'}`}>
        <div className="h-16 px-4 border-b border-slate-800 flex items-center justify-between">
          <div className="flex items-center gap-2.5">
            <div className="w-9 h-9 rounded-lg bg-gradient-to-br from-sky-500 to-teal-500 flex items-center justify-center">
              <Shield className="w-5 h-5 text-white" />
            </div>
            <div>
              <div className="text-sm font-bold text-white leading-tight">Thadayam AI</div>
              <div className="text-[10px] text-sky-400">Yaazhi Techies</div>
            </div>
          </div>
          <button onClick={() => setMobileOpen(false)} className="lg:hidden text-slate-400"><X className="w-5 h-5" /></button>
        </div>

        <nav className="flex-1 p-3 space-y-1 overflow-y-auto">
          {NAV_ITEMS.map((item) => {
            const Icon = item.icon
            const active = tab === item.id
            return (
              <button
                key={item.id}
                onClick={() => { setTab(item.id); setMobileOpen(false) }}
                className={`w-full flex items-center gap-2.5 px-3 py-2 rounded-lg text-xs font-medium transition ${
                  active
                    ? 'bg-sky-600/20 text-sky-300 border border-sky-500/30'
                    : 'text-slate-400 hover:bg-slate-800/70 hover:text-slate-100 border border-transparent'
                }`}
              >
                <Icon className="w-4 h-4 shrink-0" />
                <span>{item.label}</span>
              </button>
            )
          })}
        </nav>

        <div className="p-3 border-t border-slate-800">
          <div className="bg-slate-950 rounded-lg p-2.5 mb-2">
            <div className="text-xs font-medium text-white truncate">{user.full_name}</div>
            <div className="text-[10px] text-sky-400 uppercase font-semibold">{user.role}</div>
          </div>
          <button onClick={logout} className="w-full flex items-center justify-center gap-1.5 py-1.5 rounded-lg text-xs text-slate-400 hover:text-white hover:bg-slate-800 transition">
            <LogOut className="w-3.5 h-3.5" /> Sign Out
          </button>
        </div>
      </aside>

      {/* Main content */}
      <div className="flex-1 flex flex-col min-w-0">
        <header className="h-16 bg-slate-900/70 backdrop-blur border-b border-slate-800 px-4 lg:px-6 flex items-center justify-between sticky top-0 z-30">
          <div className="flex items-center gap-3">
            <button onClick={() => setMobileOpen(true)} className="lg:hidden text-slate-300"><Menu className="w-5 h-5" /></button>
            <h1 className="text-sm font-semibold text-white">{activeLabel}</h1>
          </div>
          <div className="flex items-center gap-3 text-[11px]">
            <span className={`inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full border ${wsLive ? 'bg-emerald-500/10 border-emerald-500/30 text-emerald-300' : 'bg-amber-500/10 border-amber-500/30 text-amber-300'}`}>
              <span className={`w-1.5 h-1.5 rounded-full ${wsLive ? 'bg-emerald-400 animate-pulse' : 'bg-amber-400'}`} /> {wsLive ? 'LIVE WS' : 'Reconnecting'}
            </span>
            <span className="hidden sm:inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full bg-sky-500/10 border border-sky-500/30 text-sky-300">
              Local Ollama · SHA-256 Audit
            </span>
          </div>
        </header>

        {liveToast && (
          <div className="mx-4 lg:mx-6 mt-3 rounded-lg bg-emerald-500/15 border border-emerald-500/40 text-emerald-200 text-xs px-4 py-2.5 flex items-center justify-between">
            <span>{liveToast}</span>
            <button onClick={() => setTab('conversations')} className="underline text-emerald-300 font-semibold ml-4">Open Chat</button>
          </div>
        )}

        <main key={refreshTick} className="flex-1 p-4 lg:p-6 max-w-[1600px] w-full mx-auto">
          {tab === 'overview' && <OverviewPage onNavigate={setTab} />}
          {tab === 'cases' && <CasesPage user={user} />}
          {tab === 'conversations' && <ConversationsPage user={user} />}
          {tab === 'connectors' && <ConnectorsPage user={user} />}
          {tab === 'indicators' && <IndicatorsPage user={user} />}
          {tab === 'correlation' && <CorrelationGraphPage user={user} />}
          {tab === 'profiles' && <ProfilesScamPage user={user} />}
          {tab === 'evidence' && <EvidenceReportsPage user={user} />}
          {tab === 'evaluation' && <EvaluationPage user={user} />}
          {tab === 'alerts' && <AlertsSecurityPage user={user} />}
        </main>
      </div>
    </div>
  )
}
