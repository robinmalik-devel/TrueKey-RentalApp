import { useEffect, useRef, useState, type FormEvent } from 'react'
import { Navigate, useNavigate, useSearchParams } from 'react-router-dom'
import { ApiError, api } from '../api.ts'
import { useAuth } from '../authContext.ts'
import { formatPhone } from '../format.ts'
import { safeNext } from '../nav.ts'

type Step = { kind: 'phone' } | { kind: 'code'; phone: string; devCode?: string }

function useCountdown() {
  const [secondsLeft, setSecondsLeft] = useState(0)
  useEffect(() => {
    if (secondsLeft <= 0) return
    const t = setTimeout(() => setSecondsLeft((s) => s - 1), 1000)
    return () => clearTimeout(t)
  }, [secondsLeft])
  return [secondsLeft, setSecondsLeft] as const
}

export default function LoginPage() {
  const { user, login } = useAuth()
  const navigate = useNavigate()
  const [params] = useSearchParams()
  const next = safeNext(params.get('next'))

  const [step, setStep] = useState<Step>({ kind: 'phone' })
  const [phone, setPhone] = useState('')
  const [code, setCode] = useState('')
  const [error, setError] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)
  const [resendIn, setResendIn] = useCountdown()
  const codeInput = useRef<HTMLInputElement>(null)

  // Already logged in (e.g. opened /login in a second tab).
  if (user && step.kind === 'phone') return <Navigate to={next} replace />

  const sendCode = async (target: string) => {
    setBusy(true)
    setError(null)
    try {
      const res = await api.requestCode(target)
      setStep({ kind: 'code', phone: target, devCode: res.dev_code })
      setCode('')
      setResendIn(res.resend_after)
      setTimeout(() => codeInput.current?.focus(), 0)
    } catch (e) {
      setError(e instanceof ApiError && e.fields.phone ? e.fields.phone.join(' ') : (e as Error).message)
    } finally {
      setBusy(false)
    }
  }

  const submitPhone = (e: FormEvent) => {
    e.preventDefault()
    void sendCode(`+91${phone}`)
  }

  const submitCode = async (value: string) => {
    if (step.kind !== 'code' || value.length !== 6 || busy) return
    setBusy(true)
    setError(null)
    try {
      const { user: loggedIn, isNew } = await login(step.phone, value)
      if (isNew || !loggedIn.name) {
        navigate(`/welcome?next=${encodeURIComponent(next)}`, { replace: true })
      } else {
        navigate(next, { replace: true })
      }
    } catch (e) {
      setError(e instanceof ApiError && e.fields.code ? e.fields.code.join(' ') : (e as Error).message)
      setCode('')
      codeInput.current?.focus()
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="auth-card">
      {step.kind === 'phone' ? (
        <form onSubmit={submitPhone} noValidate>
          <h1>Log in or sign up</h1>
          <p className="muted">We'll text you a 6-digit code. No passwords.</p>
          <label className="field">
            <span>Mobile number</span>
            <div className="phone-input">
              <span className="phone-prefix">+91</span>
              <input
                className="input"
                type="tel"
                inputMode="numeric"
                autoComplete="tel-national"
                placeholder="98765 43210"
                value={phone}
                onChange={(e) => setPhone(e.target.value.replace(/\D/g, '').slice(0, 10))}
                autoFocus
                aria-invalid={!!error}
              />
            </div>
          </label>
          {error && <p className="form-error" role="alert">{error}</p>}
          <button type="submit" className="button-primary" disabled={busy || phone.length !== 10}>
            {busy ? 'Sending…' : 'Send code'}
          </button>
        </form>
      ) : (
        <form
          onSubmit={(e) => {
            e.preventDefault()
            void submitCode(code)
          }}
          noValidate
        >
          <h1>Enter the code</h1>
          <p className="muted">
            Sent to {formatPhone(step.phone)}.{' '}
            <button
              type="button"
              className="link-button inline"
              onClick={() => {
                setStep({ kind: 'phone' })
                setError(null)
              }}
            >
              Change number
            </button>
          </p>
          {step.devCode && (
            <p className="dev-hint">
              Dev mode: your code is <strong>{step.devCode}</strong>
            </p>
          )}
          <label className="field">
            <span>6-digit code</span>
            <input
              ref={codeInput}
              className="input code-input"
              type="text"
              inputMode="numeric"
              autoComplete="one-time-code"
              value={code}
              onChange={(e) => {
                const value = e.target.value.replace(/\D/g, '').slice(0, 6)
                setCode(value)
                if (value.length === 6) void submitCode(value)
              }}
              aria-invalid={!!error}
            />
          </label>
          {error && <p className="form-error" role="alert">{error}</p>}
          <button type="submit" className="button-primary" disabled={busy || code.length !== 6}>
            {busy ? 'Checking…' : 'Continue'}
          </button>
          <p className="muted small center">
            {resendIn > 0 ? (
              `Resend code in ${resendIn}s`
            ) : (
              <button type="button" className="link-button inline" onClick={() => void sendCode(step.phone)} disabled={busy}>
                Resend code
              </button>
            )}
          </p>
        </form>
      )}
    </div>
  )
}
