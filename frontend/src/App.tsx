import { lazy, Suspense, type ReactNode } from 'react'
import { Navigate, Route, Routes } from 'react-router-dom'

import { AppShell } from '@/components/layout/AppShell'
import { AuthProvider, useAuth } from '@/lib/auth'
import LoginPage from '@/pages/LoginPage'
import NotFoundPage from '@/pages/NotFoundPage'
import SecurityPage from '@/pages/SecurityPage'
import ShowcasePage from '@/pages/ShowcasePage'

const ModelDetailPage = lazy(() => import('@/pages/ModelDetailPage'))

function AuthGate({ children }: { children: ReactNode }) {
  const { user, authRequired, isLoading } = useAuth()
  if (isLoading) {
    return <p className="py-20 text-center text-xs text-ink-muted">Checking session…</p>
  }
  if (authRequired && !user) {
    return <LoginPage />
  }
  return <>{children}</>
}

export default function App() {
  return (
    <AuthProvider>
      <Routes>
        <Route element={<AppShell />}>
          <Route
            index
            element={
              <AuthGate>
                <ShowcasePage />
              </AuthGate>
            }
          />
          <Route path="models" element={<Navigate to="/#models" replace />} />
          <Route path="alerts" element={<Navigate to="/#alerts" replace />} />
          <Route
            path="security"
            element={
              <AuthGate>
                <SecurityPage />
              </AuthGate>
            }
          />
          <Route
            path="models/:modelId"
            element={
              <AuthGate>
                <Suspense fallback={<p className="py-20 text-center text-xs text-ink-muted">Loading…</p>}>
                  <ModelDetailPage />
                </Suspense>
              </AuthGate>
            }
          />
          <Route path="*" element={<NotFoundPage />} />
        </Route>
      </Routes>
    </AuthProvider>
  )
}
