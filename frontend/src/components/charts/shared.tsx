import type { ReactNode } from 'react'

import { VIZ } from '@/lib/severity'

export const axisTick = { fill: VIZ.textMuted, fontSize: 10, fontFamily: 'JetBrains Mono Variable, monospace' }
export const axisLine = { stroke: VIZ.axis }
export const cursorStyle = { stroke: VIZ.current, strokeWidth: 1.2, strokeDasharray: '4 4', strokeOpacity: 0.55 }

export function TooltipShell({ title, children }: { title: string; children: ReactNode }) {
  return (
    <div className="min-w-[172px] rounded-2xl border border-white/80 bg-white/55 px-3.5 py-2.5 text-xs shadow-glass-lg ring-1 ring-black/5 backdrop-blur-2xl backdrop-saturate-150">
      <div className="mb-2 max-w-[220px] truncate font-medium text-ink-muted">{title}</div>
      <div className="space-y-1.5">{children}</div>
    </div>
  )
}

/** Value leads, label follows; the series is keyed by a short stroke, not a box. */
export function TooltipRow({ color, label, value, shape = 'line' }: { color: string; label: string; value: string; shape?: 'line' | 'bar' }) {
  return (
    <div className="flex items-center gap-2">
      <span
        aria-hidden
        className={shape === 'bar' ? 'h-2 w-2 rounded-[2px]' : 'h-0.5 w-3 rounded-full'}
        style={{ background: color }}
      />
      <span className="font-mono tabular-nums text-ink">{value}</span>
      <span className="text-ink-muted">{label}</span>
    </div>
  )
}
