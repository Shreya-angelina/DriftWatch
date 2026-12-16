import { useQuery, useQueryClient } from '@tanstack/react-query'
import { createContext, useCallback, useContext, useEffect, useMemo, type ReactNode } from 'react'

import { api, ApiError, setCsrfToken, UNAUTHORIZED_EVENT } from '@/lib/api'
import type { AppUser, Role, SessionInfo } from '@/types/api'

const RANK: Record<Role, number> = { viewer: 0, editor: 1, admin: 2 }

interface AuthValue {
  user: AppUser | null
  role: Role
  authRequired: boolean
  /** True when the signed-in role is at least `needed`. The server enforces this too. */
  can: (needed: Role) => boolean
  signIn: (email: string, password: string) => Promise<void>
  signOut: () => Promise<void>
}

const AuthContext = createContext<AuthValue | null>(null)

export function useAuth(): AuthValue {
  const value = useContext(AuthContext)
  if (!value) throw new Error('useAuth must be used inside <AuthGate>')
  return value
}

/** Resolves the session once; renders `fallback` (the login page) when sign-in is required. */
export function AuthGate({ children, fallback }: { children: ReactNode; fallback: ReactNode }) {
  const client = useQueryClient()
  const session = useQuery({
    queryKey: ['session'],
    queryFn: api.session,
    retry: false,
    staleTime: 60_000,
  })

  useEffect(() => {
    setCsrfToken(session.data?.csrf_token ?? null)
  }, [session.data])

  // Any API call that comes back 401 means the session ended (expired, revoked, signed out).
  useEffect(() => {
    const onLost = () => {
      setCsrfToken(null)
      client.setQueryData(['session'], null)
      client.removeQueries({ predicate: (q) => q.queryKey[0] !== 'session' })
    }
    window.addEventListener(UNAUTHORIZED_EVENT, onLost)
    return () => window.removeEventListener(UNAUTHORIZED_EVENT, onLost)
  }, [client])

  const signIn = useCallback(
    async (email: string, password: string) => {
      const info = await api.login(email, password)
      setCsrfToken(info.csrf_token)
      client.removeQueries({ predicate: (q) => q.queryKey[0] !== 'session' })
      client.setQueryData<SessionInfo>(['session'], info)
    },
    [client],
  )

  const signOut = useCallback(async () => {
    try {
      await api.logout()
    } finally {
      setCsrfToken(null)
      client.clear()
      client.setQueryData(['session'], null)
    }
  }, [client])

  const info = session.data
  const value = useMemo<AuthValue>(
    () => ({
      user: info?.user ?? null,
      role: info?.role ?? 'viewer',
      authRequired: info?.auth_required ?? true,
      can: (needed) => RANK[info?.role ?? 'viewer'] >= RANK[needed],
      signIn,
      signOut,
    }),
    [info, signIn, signOut],
  )

  if (session.isLoading) return null
  const unauthenticated =
    !info || (session.error instanceof ApiError && session.error.status === 401)
  if (unauthenticated) {
    // A network failure is not a sign-out: say so instead of showing a login form.
    if (session.error instanceof ApiError && session.error.status === 0) {
      return (
        <p role="alert" className="p-10 text-center text-sm text-ink-muted">
          {session.error.message}
        </p>
      )
    }
    return <AuthContext.Provider value={value}>{fallback}</AuthContext.Provider>
  }
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}
