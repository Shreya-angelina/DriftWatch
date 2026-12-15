import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from 'react'
import { useQueryClient } from '@tanstack/react-query'

import { api, setUnauthorizedHandler } from '@/lib/api'
import type { UserRead } from '@/types/api'

interface AuthContextValue {
  user: UserRead | null
  authRequired: boolean
  allowSelfRegistration: boolean
  isLoading: boolean
  login: (email: string, password: string) => Promise<UserRead>
  register: (email: string, password: string, fullName?: string, consentGiven?: boolean) => Promise<UserRead>
  logout: () => Promise<void>
  refreshStatus: () => Promise<void>
}

const AuthContext = createContext<AuthContextValue | null>(null)

export function AuthProvider({ children }: { children: ReactNode }) {
  const queryClient = useQueryClient()
  const [user, setUser] = useState<UserRead | null>(null)
  const [authRequired, setAuthRequired] = useState<boolean>(true)
  const [allowSelfRegistration, setAllowSelfRegistration] = useState<boolean>(true)
  const [isLoading, setIsLoading] = useState<boolean>(true)

  const refreshStatus = useCallback(async () => {
    try {
      const status = await api.authStatus()
      setAuthRequired(status.auth_required)
      setAllowSelfRegistration(status.allow_self_registration)
      setUser(status.user)
    } catch {
      setUser(null)
    } finally {
      setIsLoading(false)
    }
  }, [])

  useEffect(() => {
    void refreshStatus()
  }, [refreshStatus])

  useEffect(() => {
    setUnauthorizedHandler(() => {
      setUser(null)
      queryClient.clear()
    })
    return () => setUnauthorizedHandler(null)
  }, [queryClient])

  const login = useCallback(
    async (email: string, password: string) => {
      const loggedIn = await api.login(email, password)
      setUser(loggedIn)
      queryClient.clear()
      return loggedIn
    },
    [queryClient],
  )

  const register = useCallback(
    async (email: string, password: string, fullName?: string, consentGiven = true) => {
      const created = await api.register(email, password, fullName, consentGiven)
      setUser(created)
      queryClient.clear()
      return created
    },
    [queryClient],
  )

  const logout = useCallback(async () => {
    try {
      await api.logout()
    } finally {
      setUser(null)
      queryClient.clear()
    }
  }, [queryClient])

  const value = useMemo<AuthContextValue>(
    () => ({
      user,
      authRequired,
      allowSelfRegistration,
      isLoading,
      login,
      register,
      logout,
      refreshStatus,
    }),
    [user, authRequired, allowSelfRegistration, isLoading, login, register, logout, refreshStatus],
  )

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}

export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext)
  if (!ctx) throw new Error('useAuth must be used inside AuthProvider')
  return ctx
}
