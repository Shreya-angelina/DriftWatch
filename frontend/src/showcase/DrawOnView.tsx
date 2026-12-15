import { useInView } from 'framer-motion'
import { Fragment, useEffect, useRef, useState, type ReactNode } from 'react'

/**
 * Mounts its chart each time it scrolls into view, so Recharts' progressive line-drawing
 * animation replays on every arrival instead of only on first paint.
 */
export function DrawOnView({ children, minHeight = 260 }: { children: ReactNode; minHeight?: number }) {
  const ref = useRef<HTMLDivElement>(null)
  const inView = useInView(ref, { amount: 0.4 })
  const [run, setRun] = useState(0)
  const was = useRef(false)

  useEffect(() => {
    if (inView && !was.current) setRun((r) => r + 1)
    was.current = inView
  }, [inView])

  return (
    <div ref={ref} style={{ minHeight }}>
      {run > 0 && <Fragment key={run}>{children}</Fragment>}
    </div>
  )
}
