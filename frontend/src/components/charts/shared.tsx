import { useReducedMotion } from 'framer-motion'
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

/** Line-drawing animation is skipped for people who ask their OS for reduced motion. */
export const useChartMotion = () => !useReducedMotion()

const trim = (v: number) => String(Number(v.toFixed(2)))

/**
 * Round, readable Y ticks: 0, the warn/critical thresholds, then even steps up to a rounded max.
 * Ticks closer than ~9% of the axis to a neighbour are dropped so labels never touch (the dashed
 * threshold lines keep their own labels).
 */
export function niceTicks(dataMax: number, warning: number, critical: number) {
  const want = Math.max(critical * 1.3, dataMax)
  const step = want <= 0.5 ? 0.1 : want <= 1 ? 0.25 : want <= 2 ? 0.5 : want <= 5 ? 1 : want <= 10 ? 2 : 5
  const top = Math.ceil(want / step) * step
  const raw = [0, warning, critical]
  for (let t = step; t < top; t += step) raw.push(Number(t.toFixed(4)))
  raw.push(top)
  const sorted = [...new Set(raw.map((v) => Number(v.toFixed(4))))].sort((a, b) => a - b)
  const kept: number[] = []
  for (const t of sorted) {
    if (kept.length === 0 || t - kept[kept.length - 1] >= top * 0.09) kept.push(t)
  }
  return { top, ticks: kept, format: trim }
}

export const shortLabel = (name: string, max = 12) => (name.length > max ? `${name.slice(0, max - 1)}…` : name)
