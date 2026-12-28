import { useState, type FormEvent } from 'react'
import { useNavigate, useSearchParams } from 'react-router-dom'
import { ApiError, type Role } from '../api.ts'
import { useAuth } from '../authContext.ts'
import { safeNext } from '../nav.ts'

const ROLES: { value: Role; title: string; text: string }[] = [
  { value: 'tenant', title: "I'm looking for a home", text: 'Browse verified flats and book visits.' },
  { value: 'owner', title: 'I want to rent out my flat', text: 'List your property and find tenants.' },
]

export default function WelcomePage() {
  const { user, updateProfile } = useAuth()
  const navigate = useNavigate()
  const [params] = useSearchParams()
  const [name, setName] = useState(user?.name ?? '')
  const [role, setRole] = useState<Role>(user?.role === 'owner' ? 'owner' : 'tenant')
  const [error, setError] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)
  const staff = user?.role === 'verifier' || user?.role === 'admin'

  const submit = async (e: FormEvent) => {
    e.preventDefault()
    setBusy(true)
    setError(null)
    try {
      await updateProfile(staff ? { name: name.trim() } : { name: name.trim(), role })
      navigate(safeNext(params.get('next')), { replace: true })
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Something went wrong. Try again.')
    } finally {
      setBusy(false)
    }
  }

  return (
    <form className="auth-card" onSubmit={submit}>
      <h1>Welcome to TrueKey</h1>
      <p className="muted">Tell us a little about yourself.</p>
      <label className="field">
        <span>Your name</span>
        <input
          className="input"
          value={name}
          onChange={(e) => setName(e.target.value)}
          autoComplete="name"
          maxLength={120}
          required
          autoFocus
        />
      </label>
      {!staff && (
        <fieldset className="role-options">
          <legend>What brings you here?</legend>
          {ROLES.map((r) => (
            <label key={r.value} className={`role-option${role === r.value ? ' selected' : ''}`}>
              <input
                type="radio"
                name="role"
                value={r.value}
                checked={role === r.value}
                onChange={() => setRole(r.value)}
              />
              <span>
                <strong>{r.title}</strong>
                <span className="muted small">{r.text}</span>
              </span>
            </label>
          ))}
        </fieldset>
      )}
      {error && <p className="form-error" role="alert">{error}</p>}
      <button type="submit" className="button-primary" disabled={busy || !name.trim()}>
        {busy ? 'Saving…' : 'Continue'}
      </button>
    </form>
  )
}
