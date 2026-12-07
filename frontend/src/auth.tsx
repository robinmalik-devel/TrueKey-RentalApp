import { useCallback, useEffect, useMemo, useState, type ReactNode } from 'react'
import { Navigate, useLocation } from 'react-router-dom'
import { api, onSessionEnded, tokens, type User } from './api.ts'
import { AuthContext, useAuth } from './authContext.ts'

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<User | null>(null)
  const [ready, setReady] = useState(() => !tokens.refresh)

  // Restore a saved session.
  useEffect(() => {
    if (!tokens.refresh) return
    const ctrl = new AbortController()
    api
      .me(ctrl.signal)
      .then(setUser)
      .catch((e: Error) => {
        if (e.name !== 'AbortError') tokens.clear()
      })
      .finally(() => {
        if (!ctrl.signal.aborted) setReady(true)
      })
    return () => ctrl.abort()
  }, [])

  // Refresh token expired or revoked, here or in another tab.
  useEffect(() => {
    const off = onSessionEnded(() => setUser(null))
    const onStorage = (e: StorageEvent) => {
      if (e.key === tokens.REFRESH_KEY && !e.newValue) setUser(null)
    }
    window.addEventListener('storage', onStorage)
    return () => {
      off()
      window.removeEventListener('storage', onStorage)
    }
  }, [])

  const login = useCallback(async (phone: string, code: string) => {
    const result = await api.verifyCode(phone, code)
    tokens.set(result.access, result.refresh)
    setUser(result.user)
    return { user: result.user, isNew: result.is_new_user }
  }, [])

  const logout = useCallback(async () => {
    const refresh = tokens.refresh
    tokens.clear()
    setUser(null)
    if (refresh) await api.logout(refresh).catch(() => {}) // best effort
  }, [])

  const updateProfile = useCallback(async (changes: Partial<Pick<User, 'name' | 'role'>>) => {
    const updated = await api.updateMe(changes)
    setUser(updated)
    return updated
  }, [])

  const value = useMemo(
    () => ({ user, ready, login, logout, updateProfile }),
    [user, ready, login, logout, updateProfile],
  )
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}

/** Renders children for logged-in users; sends everyone else to /login. */
export function RequireAuth({ children }: { children: ReactNode }) {
  const { user, ready } = useAuth()
  const location = useLocation()
  if (!ready) return <p className="empty">Loading…</p>
  if (!user) {
    const next = location.pathname + location.search
    return <Navigate to={`/login?next=${encodeURIComponent(next)}`} replace />
  }
  return children
}

/** For owner-only pages. Tenants get a one-click switch instead of an error. */
export function RequireOwner({ children }: { children: ReactNode }) {
  const { user, updateProfile } = useAuth()
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)
  if (user?.role === 'owner') return children
  const staff = user?.role === 'verifier' || user?.role === 'admin'
  return (
    <div className="auth-card">
      <h1>List your property</h1>
      {staff ? (
        <p className="muted">Staff accounts can't list properties. Use an owner account.</p>
      ) : (
        <div className="stack">
          <p className="muted">
            You're signed in as a tenant. Switch to an owner account to list a flat. You can still browse
            and switch back any time from Edit profile.
          </p>
          {error && <p className="form-error">{error}</p>}
          <button
            type="button"
            className="button-primary"
            disabled={busy}
            onClick={async () => {
              setBusy(true)
              setError(null)
              try {
                await updateProfile({ role: 'owner' })
              } catch (e) {
                setError((e as Error).message)
              } finally {
                setBusy(false)
              }
            }}
          >
            {busy ? 'Switching…' : 'Switch to owner'}
          </button>
        </div>
      )}
    </div>
  )
}
