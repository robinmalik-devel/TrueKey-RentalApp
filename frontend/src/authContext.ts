import { createContext, useContext } from 'react'
import type { User } from './api.ts'

export type AuthState = {
  /** null when logged out, and while a saved session is still being checked */
  user: User | null
  /** false until the saved session (if any) has been checked */
  ready: boolean
  /** isNew is true when this login created the account. */
  login: (phone: string, code: string) => Promise<{ user: User; isNew: boolean }>
  logout: () => Promise<void>
  updateProfile: (changes: Partial<Pick<User, 'name' | 'role'>>) => Promise<User>
}

export const AuthContext = createContext<AuthState | null>(null)

export function useAuth() {
  const ctx = useContext(AuthContext)
  if (!ctx) throw new Error('useAuth must be used inside <AuthProvider>')
  return ctx
}
