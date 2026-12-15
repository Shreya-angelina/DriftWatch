import type { ReactNode } from 'react'

import { cn } from '@/lib/cn'
import { toneStyles, type Tone } from '@/lib/tone'

import { Skeleton } from './Skeleton'

interface MetricProps {
  label: string
  value: ReactNode
  unit?: string
  hint?: ReactNode
  tone?: Tone
  loading?: boolean
  className?: string
}

/** Label above, tabular monospace figure below. The only place raw numbers are styled. */
export function Metric({ label, value, unit, hint, tone = 'neutral', loading, className }: MetricProps) {
  return (
    <div className={cn('min-w-0', className)}>
      <div className="dw-label">{label}</div>
      {loading ? (
        <Skeleton className="mt-2.5 h-7 w-20" />
      ) : (
        <div className="mt-1.5 flex items-baseline gap-1.5">
          <span
            className={cn(
              'dw-metric truncate text-[26px] leading-8',
              tone === 'neutral' ? 'text-ink' : toneStyles[tone].text,
            )}
          >
            {value}
          </span>
          {unit && <span className="font-mono text-2xs text-ink-faint">{unit}</span>}
        </div>
      )}
      {hint && !loading && <div className="mt-1 text-xs text-ink-muted">{hint}</div>}
    </div>
  )
}
