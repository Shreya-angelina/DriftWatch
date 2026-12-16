import { CartesianGrid, Line, LineChart, ReferenceLine, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'

import { SeverityBadge } from '@/components/ui/SeverityBadge'
import { formatNum } from '@/lib/format'
import { VIZ } from '@/lib/severity'
import type { ColumnHistoryPoint } from '@/types/api'

import { axisLine, axisTick, cursorStyle, TooltipRow, TooltipShell, shortLabel } from './shared'

function Tip({ active, payload }: { active?: boolean; payload?: { payload: ColumnHistoryPoint }[] }) {
  const p = payload?.[0]?.payload
  if (!active || !p) return null
  return (
    <TooltipShell title={p.name}>
      <TooltipRow color={VIZ.current} label="PSI" value={formatNum(p.psi)} />
      {p.ks_statistic != null && <TooltipRow color={VIZ.accent} label="KS statistic" value={formatNum(p.ks_statistic)} />}
      <SeverityBadge severity={p.health} />
    </TooltipShell>
  )
}

/** One column's PSI across every batch, with the warning and critical thresholds. */
export function ColumnTrend({ points, warning = 0.1, critical = 0.25 }: { points: ColumnHistoryPoint[]; warning?: number; critical?: number }) {
  return (
    <div className="h-[200px]" role="img" aria-label="PSI of the selected column across batches">
      <ResponsiveContainer width="100%" height="100%">
        <LineChart data={points} margin={{ top: 8, right: 12, bottom: 0, left: 0 }}>
          <CartesianGrid stroke={VIZ.grid} vertical={false} />
          <XAxis dataKey="name" tick={axisTick} tickLine={false} axisLine={axisLine} interval="preserveStartEnd" minTickGap={18} padding={{ left: 14, right: 22 }} tickFormatter={(v: string) => shortLabel(v)} />
          <YAxis
            tick={axisTick}
            tickLine={false}
            axisLine={false}
            width={38}
            domain={[0, (max: number) => Math.max(critical * 1.3, Math.ceil(max * 10) / 10)]}
            tickFormatter={(v: number) => v.toFixed(2)}
          />
          {[warning, critical].map((y) => (
            <ReferenceLine key={y} y={y} stroke={VIZ.textMuted} strokeWidth={1.5} strokeDasharray="6 4" />
          ))}
          <Tooltip content={<Tip />} cursor={cursorStyle} />
          <Line
            type="monotone"
            dataKey="psi"
            stroke={VIZ.current}
            strokeWidth={2}
            dot={{ r: 4, fill: VIZ.current, stroke: VIZ.surface, strokeWidth: 2 }}
            activeDot={{ r: 6, fill: VIZ.current, stroke: VIZ.surface, strokeWidth: 2 }}
            connectNulls
            animationDuration={1200}
            animationEasing="ease-out"
          />
        </LineChart>
      </ResponsiveContainer>
    </div>
  )
}
