const TOKEN_KEY = 'thadayam_token'
const USER_KEY = 'thadayam_user'

export const API_BASE = (import.meta.env.VITE_API_BASE_URL || '').replace(/\/$/, '')

export function apiUrl(path: string): string {
  if (!path) return API_BASE
  if (path.startsWith('http://') || path.startsWith('https://')) return path
  return `${API_BASE}${path.startsWith('/') ? path : '/' + path}`
}

export function wsBaseUrl(): string {
  if (API_BASE) {
    return API_BASE.replace(/^https:\/\//, 'wss://').replace(/^http:\/\//, 'ws://')
  }
  const proto = window.location.protocol === 'https:' ? 'wss' : 'ws'
  return `${proto}://${window.location.host}`
}

export function getToken(): string | null {
  return localStorage.getItem(TOKEN_KEY)
}

export function getStoredUser(): any | null {
  const raw = localStorage.getItem(USER_KEY)
  try {
    return raw ? JSON.parse(raw) : null
  } catch {
    return null
  }
}

export function setAuth(token: string, user: any) {
  localStorage.setItem(TOKEN_KEY, token)
  localStorage.setItem(USER_KEY, JSON.stringify(user))
}

export function clearAuth() {
  localStorage.removeItem(TOKEN_KEY)
  localStorage.removeItem(USER_KEY)
}

export async function api<T = any>(path: string, options: RequestInit = {}): Promise<T> {
  const token = getToken()
  const headers: Record<string, string> = {
    'Content-Type': 'application/json',
    ...((options.headers as Record<string, string>) || {}),
  }
  if (token) {
    headers['Authorization'] = `Bearer ${token}`
  }
  const res = await fetch(apiUrl(path), { ...options, headers })
  if (res.status === 401 && !path.includes('/auth/login')) {
    clearAuth()
    window.location.reload()
  }
  if (!res.ok) {
    let msg = `Request failed (${res.status})`
    try {
      const err = await res.json()
      msg = err.detail || msg
    } catch {
      /* ignore */
    }
    throw new Error(msg)
  }
  return res.json()
}

export function statusBadgeClass(status: string): string {
  const s = (status || '').toLowerCase()
  if (['connected', 'active', 'approved', 'accepted', 'ok', 'delivered', 'intact', 'valid'].includes(s))
    return 'bg-emerald-500/15 text-emerald-300 border-emerald-500/30'
  if (['simulated', 'seen', 'info', 'pending approval', 'pending', 'pending_approval'].includes(s))
    return 'bg-amber-500/15 text-amber-300 border-amber-500/30'
  if (['paused', 'takeover', 'stated', 'medium', 'restricted'].includes(s))
    return 'bg-sky-500/15 text-sky-300 border-sky-500/30'
  if (['missing credentials', 'inferred', 'low'].includes(s))
    return 'bg-slate-500/20 text-slate-300 border-slate-500/30'
  return 'bg-rose-500/15 text-rose-300 border-rose-500/30'
}

export function platformLabel(p: string): string {
  const map: Record<string, string> = {
    telegram: 'Telegram',
    instagram: 'Instagram DM',
    whatsapp: 'WhatsApp',
    messenger: 'Messenger',
    x: 'X (Twitter)',
    ecommerce: 'E-Commerce',
    test_harness: 'Test Harness',
  }
  return map[p?.toLowerCase()] || p
}

export function fmtTime(ts?: string): string {
  if (!ts) return '—'
  try {
    return new Date(ts).toLocaleString([], { month: 'short', day: '2-digit', hour: '2-digit', minute: '2-digit' })
  } catch {
    return ts
  }
}
