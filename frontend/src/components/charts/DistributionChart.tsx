import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'

import { formatPct } from '@/lib/format'
import { VIZ } from '@/lib/severity'
import type { DistributionBin } from '@/types/api'

import { axisLine, axisTick, TooltipRow, TooltipShell, useChartMotion } from './shared'

function Tip({ active, payload }: { active?: boolean; payload?: { payload: DistributionBin }[] }) {
  const bin = payload?.[0]?.payload
  if (!active || !bin) return null
  return (
    <TooltipShell title={bin.label}>
      <TooltipRow shape="bar" color={VIZ.current} label="current" value={formatPct(bin.current, 1)} />
      <TooltipRow shape="bar" color={VIZ.reference} label="reference" value={formatPct(bin.reference, 1)} />
    </TooltipShell>
  )
}

/** Reference (neutral context) beside current (accent), one bar pair per bin or category. */
export function DistributionChart({ bins }: { bins: DistributionBin[] }) {
  const animate = useChartMotion()
  const crowded = bins.length > 6
  return (
    <div className="h-[240px]" role="img" aria-label="Reference versus current distribution">
      <ResponsiveContainer width="100%" height="100%">
        <BarChart data={bins} barGap={2} margin={{ top: 8, right: 8, bottom: 0, left: 0 }}>
          <CartesianGrid stroke={VIZ.grid} vertical={false} />
          <XAxis
            dataKey="label"
            tick={axisTick}
            tickLine={false}
            axisLine={axisLine}
            interval={0}
            angle={crowded ? -28 : 0}
            textAnchor={crowded ? 'end' : 'middle'}
            height={crowded ? 62 : 28}
          />
          <YAxis tick={axisTick} tickLine={false} axisLine={false} width={38} tickFormatter={(v: number) => formatPct(v)} />
          <Tooltip content={<Tip />} cursor={{ fill: 'rgba(79, 70, 229, 0.06)' }} />
          <Bar
            dataKey="reference"
            fill={VIZ.reference}
            maxBarSize={14}
            radius={[4, 4, 0, 0]}
            isAnimationActive={animate}
            animationDuration={550}
            animationEasing="ease-out"
          />
          <Bar
            dataKey="current"
            fill={VIZ.current}
            maxBarSize={14}
            radius={[4, 4, 0, 0]}
            isAnimationActive={animate}
            animationDuration={550}
            animationEasing="ease-out"
          />
        </BarChart>
      </ResponsiveContainer>
    </div>
  )
}
