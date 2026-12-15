import { lazy, Suspense } from 'react'
import { Navigate, Route, Routes } from 'react-router-dom'

import { AppShell } from '@/components/layout/AppShell'
import NotFoundPage from '@/pages/NotFoundPage'
import ShowcasePage from '@/pages/ShowcasePage'

const ModelDetailPage = lazy(() => import('@/pages/ModelDetailPage'))

export default function App() {
  return (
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
        <Route path="*" element={<NotFoundPage />} />
      </Route>
    </Routes>
  )
}
