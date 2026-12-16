import '@fontsource-variable/inter'
import '@fontsource-variable/jetbrains-mono'
import './index.css'

import { MutationCache, QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import { BrowserRouter } from 'react-router-dom'

import App from './App'
import { toast, Toaster } from './lib/toast'

// Every mutation reports its outcome: success text comes from `meta.success`, failures always
// surface the server's message unless the caller marks them `meta.silent` (it shows inline).
const queryClient = new QueryClient({
  mutationCache: new MutationCache({
    onSuccess: (_d, _v, _c, mutation) => {
      const message = mutation.meta?.success
      if (typeof message === 'string') toast.success(message)
    },
    onError: (error, _v, _c, mutation) => {
      if (!mutation.meta?.silent) toast.error(error instanceof Error ? error.message : 'Something went wrong.')
    },
  }),
  defaultOptions: {
    queries: { staleTime: 10_000, refetchOnWindowFocus: false, retry: 1 },
  },
})

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <QueryClientProvider client={queryClient}>
      <BrowserRouter future={{ v7_startTransition: true, v7_relativeSplatPath: true }}>
        <App />
        <Toaster />
      </BrowserRouter>
    </QueryClientProvider>
  </StrictMode>,
)
