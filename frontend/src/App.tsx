import { lazy, Suspense } from 'react'
import { Navigate, Route, Routes } from 'react-router-dom'

import { AppShell } from '@/components/layout/AppShell'
import NotFoundPage from '@/pages/NotFoundPage'
import LoginPage from '@/pages/LoginPage'
import ShowcasePage from '@/pages/ShowcasePage'
import { AuthGate } from '@/lib/auth'

const ModelDetailPage = lazy(() => import('@/pages/ModelDetailPage'))
const AdminPage = lazy(() => import('@/pages/AdminPage'))
const AccountPage = lazy(() => import('@/pages/AccountPage'))

export default function App() {
  return (
    <AuthGate fallback={<LoginPage />}>
    <Routes>
      <Route element={<AppShell />}>
        <Route index element={<ShowcasePage />} />
        <Route path="models" element={<Navigate to="/#models" replace />} />
        <Route path="alerts" element={<Navigate to="/#alerts" replace />} />
        <Route
          path="models/:modelId"
          element={
            <Suspense fallback={<p className="py-20 text-center text-xs text-ink-muted">Loading…</p>}>
              <ModelDetailPage />
            </Suspense>
          }
        />
        <Route
          path="admin"
          element={
            <Suspense fallback={null}>
              <AdminPage />
            </Suspense>
          }
        />
        <Route
          path="account"
          element={
            <Suspense fallback={null}>
              <AccountPage />
            </Suspense>
          }
        />
        <Route path="*" element={<NotFoundPage />} />
      </Route>
    </Routes>
    </AuthGate>
  )
}
