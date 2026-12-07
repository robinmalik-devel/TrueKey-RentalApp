import { useEffect, useRef, useState } from 'react'
import { Link, useLocation, useNavigate } from 'react-router-dom'
import { useAuth } from '../authContext.ts'
import { formatPhone } from '../format.ts'

export default function UserMenu() {
  const { user, ready, logout } = useAuth()
  const location = useLocation()
  const navigate = useNavigate()
  const [open, setOpen] = useState(false)
  const menuRef = useRef<HTMLDivElement>(null)

  useEffect(() => {
    if (!open) return
    const close = (e: MouseEvent | KeyboardEvent) => {
      if (e instanceof KeyboardEvent ? e.key === 'Escape' : !menuRef.current?.contains(e.target as Node)) {
        setOpen(false)
      }
    }
    document.addEventListener('mousedown', close)
    document.addEventListener('keydown', close)
    return () => {
      document.removeEventListener('mousedown', close)
      document.removeEventListener('keydown', close)
    }
  }, [open])

  if (!ready) return null
  if (!user) {
    if (location.pathname === '/login') return null
    const next = encodeURIComponent(location.pathname + location.search)
    return (
      <Link to={`/login?next=${next}`} className="button-secondary header-login">
        Log in
      </Link>
    )
  }

  const displayName = user.name || formatPhone(user.phone)
  return (
    <div className="user-menu" ref={menuRef}>
      <button
        type="button"
        className="avatar-button"
        aria-haspopup="menu"
        aria-expanded={open}
        onClick={() => setOpen((o) => !o)}
      >
        <span className="avatar" aria-hidden>
          {user.name ? (
            user.name.trim()[0]?.toUpperCase()
          ) : (
            <svg viewBox="0 0 24 24" width="16" height="16" fill="currentColor">
              <path d="M12 12a4.5 4.5 0 1 0 0-9 4.5 4.5 0 0 0 0 9Zm0 2c-4.4 0-8 2.2-8 5v2h16v-2c0-2.8-3.6-5-8-5Z" />
            </svg>
          )}
        </span>
        <span className="avatar-name">{displayName}</span>
      </button>
      {open && (
        <div className="menu" role="menu">
          <div className="menu-header">
            <strong>{displayName}</strong>
            <span className="muted small">
              {formatPhone(user.phone)} · {user.role === 'owner' ? 'Owner' : user.role === 'tenant' ? 'Tenant' : user.role}
            </span>
          </div>
          {user.role === 'owner' && (
            <button
              type="button"
              role="menuitem"
              className="menu-item"
              onClick={() => {
                setOpen(false)
                navigate('/my/listings')
              }}
            >
              My listings
            </button>
          )}
          <button
            type="button"
            role="menuitem"
            className="menu-item"
            onClick={() => {
              setOpen(false)
              navigate(`/welcome?next=${encodeURIComponent(location.pathname)}`)
            }}
          >
            Edit profile
          </button>
          <button
            type="button"
            role="menuitem"
            className="menu-item"
            onClick={async () => {
              setOpen(false)
              await logout()
              navigate('/')
            }}
          >
            Log out
          </button>
        </div>
      )}
    </div>
  )
}
