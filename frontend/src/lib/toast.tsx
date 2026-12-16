import { AnimatePresence, motion } from 'framer-motion'
import { CheckCircle2, OctagonAlert, X } from 'lucide-react'
import { useCallback, useEffect, useState } from 'react'

type ToastKind = 'success' | 'error'
interface ToastItem {
  id: number
  kind: ToastKind
  message: string
}

const EVENT = 'dw:toast'

/** Fire-and-forget from anywhere (hooks, mutation cache) without a React context. */
export const toast = {
  success: (message: string) => window.dispatchEvent(new CustomEvent(EVENT, { detail: { kind: 'success', message } })),
  error: (message: string) => window.dispatchEvent(new CustomEvent(EVENT, { detail: { kind: 'error', message } })),
}

let nextId = 1

export function Toaster() {
  const [items, setItems] = useState<ToastItem[]>([])
  const dismiss = useCallback((id: number) => setItems((all) => all.filter((t) => t.id !== id)), [])

  useEffect(() => {
    const onToast = (e: Event) => {
      const { kind, message } = (e as CustomEvent<{ kind: ToastKind; message: string }>).detail
      const id = nextId++
      setItems((all) => [...all.slice(-3), { id, kind, message }])
      window.setTimeout(() => dismiss(id), kind === 'error' ? 7000 : 3800)
    }
    window.addEventListener(EVENT, onToast)
    return () => window.removeEventListener(EVENT, onToast)
  }, [dismiss])

  return (
    <div
      aria-live="polite"
      aria-atomic="false"
      className="pointer-events-none fixed bottom-16 right-4 z-[70] flex w-[min(360px,calc(100vw-2rem))] flex-col gap-2 md:bottom-7 md:right-8"
    >
      <AnimatePresence initial={false}>
        {items.map((t) => (
          <motion.div
            key={t.id}
            layout
            role={t.kind === 'error' ? 'alert' : 'status'}
            initial={{ opacity: 0, y: 16, scale: 0.97 }}
            animate={{ opacity: 1, y: 0, scale: 1 }}
            exit={{ opacity: 0, x: 24 }}
            transition={{ duration: 0.25, ease: [0.22, 1, 0.36, 1] }}
            className="dw-card pointer-events-auto flex items-start gap-3 px-4 py-3 text-xs text-ink"
          >
            {t.kind === 'success' ? (
              <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-signal-emerald" aria-hidden />
            ) : (
              <OctagonAlert className="mt-0.5 h-4 w-4 shrink-0 text-signal-crimson" aria-hidden />
            )}
            <p className="flex-1 leading-5">{t.message}</p>
            <button
              type="button"
              aria-label="Dismiss"
              onClick={() => dismiss(t.id)}
              className="text-ink-faint hover:text-ink"
            >
              <X className="h-3.5 w-3.5" aria-hidden />
            </button>
          </motion.div>
        ))}
      </AnimatePresence>
    </div>
  )
}
